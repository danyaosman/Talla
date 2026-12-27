# Talla design system

The official palette lives in [the global stylesheet](../apps/web/app/style.css). Use semantic CSS properties or their Tailwind aliases. Do not copy hex values into components. Ask the founder before introducing another brand color.

| Brand token | Value | Role |
| --- | --- | --- |
| Ivory | #F7F3EB | Background and primary button foreground |
| Champagne | #B6A58F | Secondary controls, outlines and derived borders |
| Burgundy | #680C25 | Primary actions, links, selected outlines and focus ring |
| Charcoal | #242323 | Foreground, icons and dark surfaces |
| Rose | #E5D1D0 | Paused controls, selected cards and preview panels |

Use --background, --foreground, --primary, --primary-foreground, --secondary, --accent, --muted, --border and --ring. Derive quiet panels from --surface and --wash. Tailwind exposes bg-surface, text-ink, text-muted, border-line, bg-primary and bg-accent. Product color swatches describe merchandise and do not set interface colors.

## Hierarchy and spacing

Use Georgia or a serif fallback for editorial titles, product names and outfit totals. Use Arial or a sans-serif fallback for actions, captions and body text. Keep the Studio title at 20 to 25 px, section titles around 20 px, body text at 16 px and supporting text at 12 to 14 px. Reserve the larger title for entry. Use a 4 px spacing scale with 8 px card gaps, 12 to 16 px panel padding and 16 px column gaps. Round cards by 12 px, panels by 16 to 24 px and primary actions into pills.

## Interaction

Primary actions use Burgundy with Ivory labels. Secondary actions use outlined pills. Use one centered 58 px call control between 46 px microphone and camera buttons. At rest, both side controls are disabled and crossed out. Connecting shows a spinner with cancellation. Only provider readiness activates the end-call icon. Enabled tracks use dark controls. Paused tracks use Rose with a slash. Unavailable tracks use Champagne and disabled semantics. Release devices on exit.

Keep acceptance at sign-in. Increment the policy version in gate.tsx for material changes. Explain live transmission before Start call and photo submission beside the capture, upload and reuse actions. Never acquire devices on page load or start a paid preview from a voice intent alone.

## Layout and accessibility

At 768 px and above, pair the call and contextual reference panel with a compact horizontal product strip and a full-body result. Keep retailer, name, price, total and Replace visible. Put supporting details in a disclosure. Use object-fit contain for previews, never crop a body or garment. Below 768 px stack panels in reading order, allow horizontal product navigation and use normal document scrolling.

Keep text contrast at least 4.5 to 1 for normal text and 3 to 1 for large text. Use Charcoal or Burgundy over light surfaces. Give every icon control an accessible name, tooltip and visible keyboard focus. Use pressed, disabled and live status semantics. Pair state colors with shapes or text. Respect reduced motion and verify keyboard access, layout at narrow widths and full-image visibility on desktop.
