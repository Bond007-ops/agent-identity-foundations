"""Inject the two-legged OAuth credential only when the search function runs."""

import os

import requests
from google.adk.auth.auth_credential import AuthCredential
from google.adk.auth.auth_tool import AuthConfig
from google.adk.auth.credential_manager import CredentialManager
from google.adk.integrations.agent_identity import GcpAuthProvider, GcpAuthProviderScheme
from google.adk.tools.authenticated_function_tool import AuthenticatedFunctionTool

from app.salesforce_client import SalesforceClient

SALESFORCE_AUTH_PROVIDER_URI = os.environ["SALESFORCE_AUTH_PROVIDER_URI"]
CredentialManager.register_auth_provider(GcpAuthProvider())
salesforce_auth_config = AuthConfig(
    auth_scheme=GcpAuthProviderScheme(name=SALESFORCE_AUTH_PROVIDER_URI)
)


def _extract_token(credential: AuthCredential) -> str | None:
    oauth = getattr(credential, "oauth2", None)
    http = getattr(credential, "http", None)
    headers = getattr(http, "additional_headers", None) or {}
    auth = headers.get("Authorization", "")
    return (
        getattr(oauth, "access_token", None)
        or getattr(getattr(http, "credentials", None), "token", None)
        or (auth[7:] if auth.lower().startswith("bearer ") else None)
        or headers.get("X-API-Key")
        or headers.get("X-GOOG-API-KEY")
    )


def build_search_salesforce(client: SalesforceClient) -> AuthenticatedFunctionTool:
    def search_salesforce(query: str, credential: AuthCredential) -> dict:
        """Find Salesforce Files by keyword or document identifier.

        Args:
            query: A concise search phrase.
        """
        access_token = _extract_token(credential)
        if not access_token:
            return {"status": "error", "error_message": "No Salesforce access token was resolved."}
        if not query.strip():
            return {"status": "error", "error_message": "Supply a search term."}
        try:
            rows = client.search_files(access_token, query.strip())
        except (requests.RequestException, ValueError):
            return {"status": "error", "error_message": "Salesforce Files search was unavailable."}
        return {"status": "success", "query": query, "data": rows}

    return AuthenticatedFunctionTool(func=search_salesforce, auth_config=salesforce_auth_config)
