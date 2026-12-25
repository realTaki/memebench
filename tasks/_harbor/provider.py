"""Historical provider error classification; no HTTP endpoint or login handling."""
ERROR_CODES={"server_error","internal_server_error","rate_limit_exceeded","insufficient_quota",
             "invalid_api_key","authentication_error","permission_denied","context_length_exceeded",
             "invalid_request_error","model_not_found","service_unavailable","overloaded",
             "subscription_sharing_usage_limit_exceeded","subscription_sharing_workplace_individual_usage_limit_exceeded"}


def safe_error_code(event):
    response=event.get("response")
    raw=(response.get("error") if isinstance(response,dict) else None) or event.get("error") or {}
    code=raw.get("code") if isinstance(raw,dict) else None
    code=code or event.get("code")
    return code if isinstance(code,str) and code in ERROR_CODES else ("other" if code is not None else None)
