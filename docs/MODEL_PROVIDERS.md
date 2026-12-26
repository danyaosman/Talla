# Championship provider contracts

Exactly two agents use Google ADK for orchestration. Provider calls and deterministic tools never introduce extra agents. IDs below are candidates from the [review](ARCHITECTURE_REVIEW.md). Runtime compatibility, account access, processing terms and prices require validation.

| Configuration | Port and policy |
|---|---|
| LIVE_PROVIDER / LIVE_MODEL | Live Personal Stylist uses Gemini Live, candidate gemini-live-1. Stream audio and camera, receive captions, interruptions and function calls. Validate tool arguments server-side. |
| REASONING_PROVIDER / REASONING_MODEL | AI Style Director selects gemini or openai at configuration time. Candidate Gemini ID is gemini-3.1-flash-lite. Require an explicitly verified OpenAI ID when selected. Both adapters accept the same validated request and shortlisted IDs and return a typed proposal. |
| IMAGE_PROVIDER / IMAGE_MODEL | Non-blocking rendering tool. Primary feasibility candidate gemini-nano-banana-3. Test multi-image input, blocked output, fidelity, consent and quotas. |
| MODEL_MODE | Default mock in development and automated tests. Clearly label synthetic behavior. Real mode requires configured credentials, compatible IDs, rights, privacy review and spend approval. |

Capture visible items through Live and require user confirmation. Captions are transient session data. Separate vision and transcription providers are future extension points. Never silently change providers. Keep permanent credentials on the backend and log only sanitized usage and status.

Test BidiGenerateContent with context compression, one JPEG per second, 16 kHz PCM input and 24 kHz playback, input and output captions, a four-minute call, interruption and reconnect. Restore a structured summary and validated state without replaying raw media. Run identical contract fixtures for both reasoning choices. Resolve Python 3.12 dependencies and record exact SDK versions before integration. Verify selected model support and region using current official references before paid probes.
