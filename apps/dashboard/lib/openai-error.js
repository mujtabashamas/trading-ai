export async function getOpenAIError(response, instrument) {
  const payload = await response.json().catch(() => null);
  const providerError = payload?.error || {};
  const code = providerError.code || providerError.type || "unknown";
  let message = `${instrument} AI analysis is temporarily unavailable. Try again later.`;

  if (["insufficient_quota", "credit_balance_exhausted"].includes(code)) {
    message = "OpenAI API credits are exhausted. Add credits to enable new AI analysis.";
  } else if (code === "invalid_api_key" || response.status === 401) {
    message = "OpenAI rejected the configured API key. Check OPENAI_API_KEY.";
  } else if (code === "rate_limit_exceeded" || response.status === 429) {
    message = "OpenAI rate limit reached. Wait a moment, then retry.";
  }

  console.error(`${instrument} OpenAI request failed`, { status: response.status, code });
  return { status: response.status === 429 ? 503 : 502, message };
}
