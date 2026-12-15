# Salesforce Files specialist

Start from the [project instructions](../../README.md). The runtime uses a host under my.salesforce.com and a regional two-legged OAuth provider URI. The service reads the token supplied for each invocation, searches the latest document versions and enriches up to five results. Preloaded memories and session saving use the existing ADK service registry.

The Terraform folder contains the optional Google starter infrastructure for a separate environment. The verified path uses the Agents CLI. Review its default roles, telemetry, scaling and costs before using it. Do not apply both deployment methods to the same service.
