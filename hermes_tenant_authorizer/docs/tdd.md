# Technical Design Document (TDD): Nile JWT Lambda Authorizer

## Purpose
This document describes the technical implementation of the AWS Lambda Authorizer responsible for authenticating and authorizing API Gateway requests using JWT tokens issued by Nile Auth. The function ensures secure access control based on user identity and tenant membership.

## Overview
The Lambda Authorizer validates JWT tokens signed with the RS256 algorithm using public keys obtained from Nile’s JWKS endpoint. It checks the issuer and audience, extracts user and tenant details, verifies tenant access, and generates IAM policies for API Gateway to enforce authorization.

---

## Technologies Used
- **Node.js 18+**
- **jsonwebtoken** – For JWT verification and decoding.
- **jwks-rsa** – For retrieving and caching JWKS public keys.
- **AWS Lambda** – Serverless compute for the authorizer.
- **AWS API Gateway** – Integrates with the Lambda Authorizer to enforce access control.

---

## Environment Variables
| Variable | Description |
|-----------|--------------|
| `NILE_AUTH_URL` | Base URL of the Nile authentication service (issuer of the JWT). |
| `NILE_DATABASE_ID` | Expected audience value within the JWT. |
| `NODE_ENV` | (Optional) Environment identifier (e.g., development, production). |

---

## Architecture
```
handler.js
├── client (JWKS Client)
├── getKey() → retrieves public key from JWKS
├── verifyToken() → verifies JWT validity and decodes payload
├── generatePolicy() → builds IAM policy response for API Gateway
└── handler() → main Lambda entry point
```

---

## Data Flow
1. **Input**
   - API Gateway event containing:
     - `authorizationToken`: JWT in Bearer format.
     - `headers` or `queryStringParameters`: may contain tenant identifiers.

2. **Process**
   - Extract the JWT token from the `Authorization` header.
   - Retrieve the signing key from Nile’s JWKS endpoint.
   - Verify JWT token using the RS256 algorithm.
   - Validate:
     - Issuer matches `process.env.NILE_AUTH_URL`
     - Audience matches `process.env.NILE_DATABASE_ID`
   - Decode the token to extract `userId`, `email`, and `tenants`.
   - Identify the requested tenant from headers or query parameters.
   - Validate that the user has access to the requested tenant.

3. **Output**
   - Returns an IAM policy with:
     - `Effect`: “Allow” or “Deny”
     - `Resource`: The API Gateway method ARN
     - `context`: Additional user and tenant details

---

## IAM Policy Example
```json
{
  "principalId": "user-123",
  "policyDocument": {
    "Version": "2012-10-17",
    "Statement": [
      {
        "Action": "execute-api:Invoke",
        "Effect": "Allow",
        "Resource": "arn:aws:execute-api:region:account:api-id/*/*/*"
      }
    ]
  },
  "context": {
    "userId": "user-123",
    "email": "user@example.com",
    "tenantId": "tenant-001",
    "tenants": "[\"tenant-001\", \"tenant-002\"]"
  }
}
```

| Condition                  | Behavior       | Response       |
| -------------------------- | -------------- | -------------- |
| Missing token              | Reject request | `Unauthorized` |
| Invalid token signature    | Reject request | `Unauthorized` |
| Invalid issuer or audience | Reject request | `Unauthorized` |
| Tenant access denied       | Reject request | `Forbidden`    |
| Unexpected runtime error   | Reject request | `Unauthorized` |

All errors are logged with context (but without sensitive token data).