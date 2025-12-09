# AWS SAM deployment guide

Use AWS SAM to build, package, and deploy serverless applications to AWS Lambda with repeatable, CloudFormation-backed workflows. The steps below cover setup, project structure, build and deploy commands, iteration, and stack cleanup for fresh redeployments.​​

## Prerequisites
- AWS account and IAM user/role with permissions for CloudFormation, Lambda, IAM, and any services your app uses.​

- AWS CLI configured locally: run aws configure and provide Access Key, Secret Key, Region, and default output format.​

- SAM CLI installed and Docker available if building/testing with native dependencies or using sam local.​​

## Project structure
Organize each Lambda function under its own directory and keep a SAM template at the root to define resources and wiring. A common structure looks like:

- <lambda_name>/

- <lambda_name>/

- lambda_function.py | index.js (handler source)​​

- dependency files (e.g., requirements.txt, package.json)​​

- samconfig.toml (saved deployment defaults from guided deploy)​​

- template.yaml (SAM/CloudFormation template defining resources)​

The template.yaml declares Lambda functions, permissions, and any event sources (API Gateway, S3, etc.), which SAM transforms into CloudFormation for deployment.​

## Configure AWS locally
Run:

```cmd
aws configure
```

Provide credentials and defaults; commands will use these settings for packaging and deployment.​

## Build
From the project root:

```cmd
sam build
```

This processes template.yaml, resolves dependencies per runtime (e.g., pip/npm), and prepares .aws-sam/build artifacts for deployment or local testing.​​

## First-time deploy (guided)
Use guided mode to create and configure the CloudFormation stack and persist answers:

```cmd
sam deploy --guided
```

During the prompts, specify:

- Stack name (e.g., my-serverless-app)

- AWS Region

- Confirm changes before deploy

- Allow SAM CLI to create IAM roles (required for most templates)

- Save arguments to samconfig.toml (recommended)

SAM will package artifacts to an S3 bucket, create a changeset, and deploy the stack; outputs may include API endpoints and function ARNs. For stacks that create IAM resources, ensure capabilities include at least CAPABILITY_IAM or CAPABILITY_NAMED_IAM when prompted or via flags.​​

## Subsequent updates
After code or template changes, repeat:

```cmd
sam build
sam deploy
```

If guided settings were saved, sam deploy will use samconfig.toml automatically, streamlining future deployments.​​

## Cleaning up (fresh deployment)
To fully remove the deployed resources and start fresh, delete the CloudFormation stack:

```cmd
aws cloudformation delete-stack --stack-name <stack_name>
aws cloudformation wait stack-delete-complete --stack-name <stack_name>
```

Once the stack deletion completes, run sam build and sam deploy again to recreate resources cleanly.​

## Tips and good practices
- Keep handler paths and runtimes in template.yaml aligned with your directory structure to avoid build/deploy mismatches.​

- Use parameters and Outputs in template.yaml to surface values like API URLs and ARNs after deploys.​

- For functions needing native dependencies, build in a compatible environment or use SAM’s container build to ensure correct packaging for Lambda’s runtime.​​

- Use CloudWatch Logs and sam remote invoke to validate function behavior in the cloud after deployment when needed.
