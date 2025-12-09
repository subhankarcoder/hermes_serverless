# Design Document: Custom Lambda Authorizer for Nile Authentication

## Overview
This document describes the design of the custom Lambda Authorizer used for authenticating API Gateway requests using JWT tokens issued by Nile Auth. The function ensures secure access by verifying tokens and enforcing tenant-based authorization.

## Objectives
- Authenticate requests using JWT tokens from Nile.
- Validate user’s access to specific tenants.
- Provide a reusable and centralized authorization mechanism for all APIs.

## Components
### 1. JWKS Client
Uses the `jwks-rsa` library to retrieve and cache public keys from Nile’s JWKS endpoint. This ensures that token verification remains secure and efficient even when keys rotate.

### 2. Token Verification
Uses the `jsonwebtoken` library to verify JWT tokens using RS256. It checks:
- Token signature validity.
- Issuer matches `process.env.NILE_AUTH_URL`.
- Audience matches `process.env.NILE_DATABASE_ID`.

### 3. Tenant Validation
Extracts the requested tenant ID from either the request headers or query parameters and ensures that the user has access to that tenant as listed in their decoded JWT.

### 4. IAM Policy Generation
Creates an AWS IAM policy that either allows or denies API Gateway access based on the validation outcome. The policy includes a context object containing:
- `userId`
- `email`
- `tenantId`
- `tenants` (as a JSON string)

### 5. Error Handling
Any invalid or unauthorized request results in a rejected policy with an `Unauthorized` response for API Gateway.

## Flow Summary
1. Receive API Gateway request with `Authorization` header.
2. Extract and verify JWT using JWKS public key.
3. Decode token and validate issuer, audience, and tenant access.
4. Generate IAM policy with user context.
5. Return the policy to API Gateway for access enforcement.

## Security Considerations
- Public keys are fetched securely from JWKS and cached for 10 minutes.
- All verification uses RS256, a secure asymmetric algorithm.
- Tenancy validation ensures strict data isolation.
- Explicit “deny” policy returned for unauthorized access attempts.

## Future Enhancements
- Add role-based access control (RBAC) at the resource level.
- Implement caching at Lambda layer for performance optimization.
- Include enhanced audit logging for access events.
