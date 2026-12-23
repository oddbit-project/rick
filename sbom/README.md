# Software Bill of Materials (SBOM)

The SBOMs of the rick project are attached to each [release](https://github.com/oddbit-project/rick/releases).

## Files

- **sbom-cyclonedx.json** - CycloneDX format SBOM in JSON
- **sbom-spdx.json** - SPDX format SBOM in JSON
- **\*.sig** - Signature of each SBOM
- **\*.pem** - Signing certificate of each SBOM (releases after 0.8.6)

## Generation

SBOMs are generated, scanned, signed and attached by the GitHub Actions workflow (`.github/workflows/sbom.yml`) when a
release is published.

## Verification

The SBOMs are signed with [cosign](https://github.com/sigstore/cosign), using the identity of the release workflow.
To verify one, download it with its `.sig` and `.pem` files and replace `<tag>` with the release tag:

```bash
cosign verify-blob sbom-cyclonedx.json \
  --signature sbom-cyclonedx.json.sig \
  --certificate sbom-cyclonedx.json.pem \
  --certificate-identity "https://github.com/oddbit-project/rick/.github/workflows/sbom.yml@refs/tags/<tag>" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com"
```

## Formats

### SPDX (Software Package Data Exchange)
SPDX is an ISO/IEC standard (ISO/IEC 5962:2021) for communicating software bill of materials information.

### CycloneDX
CycloneDX is a lightweight SBOM standard designed for use in application security contexts and supply chain component analysis.

## Usage

These SBOM files can be used for:
- Supply chain security analysis
- License compliance verification
- Vulnerability tracking
- Dependency auditing
- Software composition analysis

## Tools

The SBOMs are generated using:
- **cyclonedx-bom** - Official CycloneDX Python tool, for the CycloneDX SBOM
- **syft** - Anchore SBOM generator, for the SPDX SBOM

Both are scanned for known vulnerabilities with **grype**.
