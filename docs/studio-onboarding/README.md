# Personal Styling Studio | Visual review, 2 January 2027

Local Chrome with emulated Firebase guest identities, mock Studio routes and mock WebSocket events. The image-free product fixtures show the existing fallback. No production release, real inference, photo processing or checkout.

| State | Before | After | Measured rectangles | Document height |
| --- | --- | --- | ---: | ---: |
| Desktop entry, 1440 x 900 | [Before](desktop-entry-before.png) | [After](desktop-entry-after.png) | 14 | 971 px |
| Desktop selection, 1440 x 900 | [Before](desktop-look-before.png) | [After](desktop-look-after.png) | 17 | 971 px |
| Phone entry, 390 x 844 | [Before](mobile-entry-before.png) | [After](mobile-entry-after.png) | 14 | 1073 px |
| Phone selection, 390 x 844 | [Before](mobile-look-before.png) | [After](mobile-look-after.png) | 17 | 1202 px |

[Desktop starter](conversation.png) / [Phone starter](mobile-conversation.png) / [Raw comparison](rectangles.json)

All 62 rectangles matched exactly. Each capture includes document size, initial scroll offsets and grid gap. The browser test also hides the overlay root and checks equality within the same page. These are matched-state layout comparisons. The app already scrolls on small screens. No additional scrolling or document height appeared.

## Interaction

The portal sits directly under body at layer 35. Only hint buttons accept pointer events. The four two-second rings stop on connection and are omitted with reduced motion. First use shows Start your styling session above the phone when space permits. Connecting or dismissing Start shows a compact Try saying example below the call area. On narrow screens it sits below the transcript to keep captions readable. Examples change only on Next example. A successful look retires both opening tips. Changing the look, opening the preview workflow or populating the bag retires the relevant guidance. Escape or the close button dismisses just the current hint. There is no focus trap. When a safe position is unavailable the hint hides until its anchor has room. A hint may temporarily cover noninteractive imagery or text.

Completed hint IDs use talla:coach:v1 followed by the Firebase UID. The existing account-keyed gate separates guests and signed-in users. Account deletion clears this browser's key. A storage error leaves progress in memory for the mounted Studio. No cross-device synchronization. The application still controls all media permissions, preview consent and purchase confirmation.

## Verification

Run npm run check and npx playwright test --config coach.config.ts from apps/web. The dedicated config uses local ports 3027 and 9099. Set STUDIO_CAPTURE to a local directory to export screenshots and measurements. Tests use Chrome with simulated devices, including widths of 320, 360, 390, 768 and 1440 CSS pixels. No real mobile device or other browser engine was tested.

Offline catalogue candidate generation found these counts using the exact examples and otherwise empty profiles. Feasibility does not guarantee a model selection, size availability or retailer stock.

| Example | Women | Men |
| --- | ---: | ---: |
| Dinner with shoes under AED 500 | 390 | 58 |
| Smart casual work under AED 400 | 140 | 40 |
| Top and shoes with owned trousers | 32 | 28 |
| Modest special occasion under AED 600 | 131 | 9 |

The separate local preview on port 3014 uses an emulator-only mock socket with local-1 consent and no media. Start and End were verified against that socket. It does not provide voice inference.
