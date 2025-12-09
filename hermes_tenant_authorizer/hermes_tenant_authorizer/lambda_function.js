const jwt = require('jsonwebtoken');
const jwksClient = require('jwks-rsa');

// Initializing JWKS client for Nile
const client = jwksClient({
  jwksUri: `${process.env.NILE_AUTH_URL}/.well-known/jwks.json`,
  cache: true,
  cacheMaxAge: 600000,
  rateLimit: true,
  jwksRequestsPerMinute: 10
});

// Getting signing key from JWKS
function getKey(header, callback) {
  client.getSigningKey(header.kid, (err, key) => {
    if (err) {
      callback(err);
      return;
    }
    const signingKey = key.getPublicKey();
    callback(null, signingKey);
  });
}

// Verifying and decode JWT token
async function verifyToken(token) {
  return new Promise((resolve, reject) => {
    jwt.verify(
      token,
      getKey,
      {
        algorithms: ['RS256'],
        issuer: process.env.NILE_AUTH_URL,
        audience: process.env.NILE_DATABASE_ID
      },
      (err, decoded) => {
        if (err) {
          reject(err);
        } else {
          resolve(decoded);
        }
      }
    );
  });
}

// Generating IAM policy
function generatePolicy(principalId, effect, resource, context = {}) {
  const authResponse = {
    principalId: principalId
  };

  if (effect && resource) {
    authResponse.policyDocument = {
      Version: '2012-10-17',
      Statement: [
        {
          Action: 'execute-api:Invoke',
          Effect: effect,
          Resource: resource
        }
      ]
    };
  }

  // Pass tenant and user info to downstream Lambda
  if (Object.keys(context).length > 0) {
    authResponse.context = context;
  }

  return authResponse;
}

// Main Lambda handler
exports.handler = async (event) => {
  console.log('Authorizer event:', JSON.stringify(event, null, 2));

  try {
    // Extract token from Authorization header
    token = event.headers?.authorization?.replace(/^Bearer\s+/i, '');
    
    if (!token) {
      console.error('No token provided');
      throw new Error('Unauthorized');
    }

    // Verify JWT token
    const decoded = await verifyToken(token);
    console.log('Decoded token:', JSON.stringify(decoded, null, 2));

    // Extract user and tenant information from token
    const userId = decoded.sub || decoded.user_id;
    const email = decoded.email;
    const tenants = decoded.tenants || [];
    
    // Extract tenant from request path or headers
    const requestedTenantId = event.headers?.['x-tenant-id'] || 
                               event.queryStringParameters?.tenantId;

    // Validate user has access to requested tenant
    if (requestedTenantId) {
      const hasAccess = tenants.some(t => t.id === requestedTenantId);
      if (!hasAccess) {
        console.error(`User ${userId} doesn't have access to tenant ${requestedTenantId}`);
        throw new Error('Forbidden');
      }
    }

    // Generate allow policy with context
    return generatePolicy(
      userId,
      'Allow',
      event.methodArn,
      {
        userId: userId,
        email: email,
        tenantId: requestedTenantId || (tenants[0]?.id || ''),
        tenants: JSON.stringify(tenants.map(t => t.id))
      }
    );

  } catch (error) {
    console.error('Authorization failed:', error);
    
    // Return explicit deny for security
    if (error.message === 'Unauthorized' || error.message === 'Forbidden') {
      throw new Error('Unauthorized');
    }
    
    throw new Error('Unauthorized');
  }
};
