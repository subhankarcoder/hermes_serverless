# ADR: Implement Custom Lambda Authorizer for Nile JWT Authentication

## Status
Accepted

## Context
The API Gateway requires a secure way to authorize users based on tokens issued by Nile Auth. Standard AWS authorizers or Cognito are not directly compatible with Nile’s JWT structure and JWKS endpoint. Therefore, a custom Lambda Authorizer is needed to validate tokens, check tenant access, and generate IAM policies dynamically.

## Decision
A custom AWS Lambda Authorizer was implemented using `jsonwebtoken` and `jwks-rsa` libraries. This Lambda:
- Fetches and caches the JWKS from Nile.
- Verifies JWT tokens signed with the RS256 algorithm.
- Validates token issuer and audience against environment variables.
- Extracts user and tenant information.
- Ensures the user has access to the requested tenant.
- Generates an IAM policy allowing or denying access accordingly.

## Consequences
### Positive
- Centralized authentication logic.
- Supports multi-tenant access control.
- Integrates seamlessly with Nile Auth.

### Negative
- Introduces an extra Lambda invocation for each API call.
- Requires maintenance if Nile’s JWKS or token schema changes.

## Alternatives Considered
1. **Using Cognito Authorizer** – Not feasible due to Nile’s custom JWT format.
2. **Hardcoding Public Keys** – Less secure and not scalable when keys rotate.
3. **Inline Authorization in Each Lambda** – Duplicated logic and poor maintainability.

## References
- Nile Auth documentation: `/well-known/jwks.json`
- AWS Lambda Authorizer documentation: https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-use-lambda-authorizer.html
