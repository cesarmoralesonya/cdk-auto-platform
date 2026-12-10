# GitHub OIDC trust

`GitHubOidc` creates an IAM role that GitHub Actions workflows assume through OpenID Connect. From 2.0.0 the trust is scoped to the repositories you list.

```python
GitHubOidc(scope, repositories=["owner/repo"])
GitHubOidc(scope, repositories=["owner/repo"], environments=["prod"])
```

- `repositories` is required and must not be empty. Each entry is `owner/repo`. Wildcards are refused.
- Without `environments` the trust accepts `repo:owner/repo:*`. This is the WEAKER mode: any branch, tag or pull request workflow of a listed repository can assume the role, so it is as trusted as write access to that repository. Pass `environments` for any role that deploys, and protect those GitHub environments with required reviewers.
- With `environments` the trust accepts only `repo:owner/repo:environment:<env>` for each pair.
- Calling the construct without `repositories` raises at synth and shows the new call.

## Verify against a real role

Run this against a deployed role. It is not run by the test suite. Replace the placeholders.

```bash
aws iam get-role --role-name github-actions-role \
  --query 'Role.AssumeRolePolicyDocument.Statement[0].Condition'
```

The output must show `StringEquals` on `aud` and a `StringLike` on `sub` listing only your repositories. IAM cannot simulate a trust policy, so the end to end check is a workflow in a listed repository that assumes the role (expected to succeed) and one in an unlisted repository (expected to fail with `Not authorized to perform sts:AssumeRoleWithWebIdentity`). CloudTrail `AssumeRoleWithWebIdentity` events show the `sub` claim.
