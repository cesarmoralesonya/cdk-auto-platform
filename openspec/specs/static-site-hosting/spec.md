# static-site-hosting Specification

## Purpose

Host a static site on a private bucket behind CloudFront with alias records, never allowing a public bucket or a dangling name.

## Requirements

### Requirement: The bucket is private
The bucket SHALL block all public access, enforce TLS and be encrypted.

#### Scenario: Bucket settings
- **WHEN** the package is synthesised
- **THEN** public access is fully blocked, TLS is enforced and encryption is enabled

### Requirement: HTTP redirects to HTTPS
The distribution SHALL redirect HTTP to HTTPS.

#### Scenario: Viewer policy
- **WHEN** the package is synthesised
- **THEN** the default behaviour uses a redirect policy

### Requirement: A certificate is required
The package SHALL raise when no certificate reference is given.

#### Scenario: No certificate
- **WHEN** the package is built without a certificate
- **THEN** construction raises and names the argument

### Requirement: SPA responses are opt in
SPA error responses SHALL exist only when requested.

#### Scenario: Not requested
- **WHEN** the package is built without the option
- **THEN** no custom error response exists

#### Scenario: Requested
- **WHEN** the option is set
- **THEN** 404 and 403 return the index with status 200
