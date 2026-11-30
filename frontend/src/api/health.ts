export type ProviderStatus = {
  configured: boolean;
  mode: "sandbox" | "configured";
};

export type HealthResponse = {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  database: "ok" | "unavailable";
  sandbox: boolean;
  voice_primary: boolean;
  execution: "confirmation_required";
  integrations: {
    gemini: ProviderStatus;
    sarvam: ProviderStatus;
    langfuse: ProviderStatus;
  };
};

function isProvider(value: unknown): value is ProviderStatus {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const provider = value as Record<string, unknown>;
  return (
    typeof provider.configured === "boolean" &&
    (provider.mode === "sandbox" || provider.mode === "configured")
  );
}

function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const body = value as Record<string, unknown>;
  const integrations = body.integrations;
  if (typeof integrations !== "object" || integrations === null) {
    return false;
  }
  const providers = integrations as Record<string, unknown>;
  return (
    (body.status === "ok" || body.status === "degraded") &&
    typeof body.service === "string" &&
    typeof body.version === "string" &&
    typeof body.environment === "string" &&
    (body.database === "ok" || body.database === "unavailable") &&
    typeof body.sandbox === "boolean" &&
    body.voice_primary === true &&
    body.execution === "confirmation_required" &&
    isProvider(providers.gemini) &&
    isProvider(providers.sarvam) &&
    isProvider(providers.langfuse)
  );
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch("/api/health", {
    signal,
    headers: { Accept: "application/json" },
  });
  if (response.status !== 200 && response.status !== 503) {
    throw new Error(`Health check failed (${response.status})`);
  }
  const body: unknown = await response.json();
  if (!isHealthResponse(body)) {
    throw new Error("Health payload was not recognized");
  }
  return body;
}

