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

### Official typography

Load Cormorant Garamond and Inter once in the shared root layout using Next.js next/font/google. Keep the Talla logo as an image. Use the same typography for the Studio, profile, sign-in, dialogs, shopping and try-on.

- Cormorant Garamond uses 600 for page and section headings and 500 for editorial lines. Use --type-editorial or Tailwind font-serif. Set section headings at 22 to 24 px with 1.15 line height, page headings at 26 to 32 px and entry titles at up to 40 px. The in-call title stays at 16 to 18 px.
- Inter uses 400 for body, form values and captions, 500 for navigation, buttons, product names and prices, and 600 sparingly for emphasis. Use --type-interface or Tailwind font-sans. Set body text at 16 px with 1.5 line height. Keep product names and controls around 14 px and supporting text at 12 to 14 px. Use uppercase retailer labels with 0.1em tracking and tabular numerals for price comparisons.
- Tailwind text-section, text-label and text-caption map to --type-section, --type-label and --type-caption. Prefer these tokens to component-specific font definitions.

Use a 4 px spacing scale with 8 px card gaps, 12 to 16 px panel padding and 16 px column gaps. Round cards by 12 px, panels by 16 to 24 px and primary actions into pills.

## Interaction

Primary actions use Burgundy with Ivory labels. Secondary actions use outlined pills. Overlay controls at the bottom center of the video. Use 22 px icons in 40 px circles. Only the live end-call button grows to 60 px (48 px on small phones). Use Rose for all three controls until connected and Burgundy for the live end-call button. Distinguish start and end by handset shape and accessible label. At rest, both side controls are disabled and crossed out. Connecting shows a spinner with cancellation. Only provider readiness activates the end-call icon. Enabled tracks use dark controls. Paused tracks use Rose with a slash. During a live call, unavailable tracks use Champagne and disabled semantics. Release devices on exit.

Keep acceptance at sign-in. Increment the policy version in gate.tsx for material changes. Explain live transmission before Start call and photo submission beside the capture, upload and reuse actions. Never acquire devices on page load or start a paid preview from a voice intent alone.

## Layout and accessibility

At 768 px and above, use a 55/45 grid with a 16 px gap. Stack Conversation beneath the call in the left column. Recommendations and try-on fill the combined height on the right, split equally up to 1199 px and 48/52 above. Align the bottom of try-on with Conversation. Size the grid from the small viewport height minus the measured header and space for Conversation. Use a 428 to 680 px stage, with a 396 px minimum on short screens. Never recalculate panel sizes from product counts, job status, errors or bag visibility. Scroll overflow within each panel. Keep Conversation in the left column with a 58 px scrolling log (42 px on shorter screens). Below 768 px use natural page flow in call, conversation, selection and preview order.

## Loading states

During authentication, keep the logo and reserve navigation space. Reuse the Studio grid, control positions and panel headings, or the profile sidebar and form on /profile. Render only placeholders until access is confirmed. Never initialize media or generate requests from a skeleton.

Use the same 2:3 frame for the try-on aura and generated image. Layer soft gradients from the brand tokens and pulse a decorative sparkle. Place the message beside the frame on desktop and over it on mobile. Keep cancellation below the card once the job can be cancelled. Announce the loading message once without estimated progress. Fade in the image after decoding and enlarge it only on explicit activation. Disable motion for reduced-motion preferences.

## Studio conventions

- Keep brand imagery proportional. Use a compact horizontal card with a 3:4 uncropped garment image on the left and a tracked retailer link, short Inter 500 product name, price and actions on the right. Center and cap the single card. Use fixed-width cards in a snap carousel for multiple pieces and show navigation only on overflow. Keep lock, add and replace together inside each card. Preserve full names in expandable styling notes within the same panel.
- Name the selection according to scope. Mark owned roles separately, exclude them from new-item totals and never offer them for sale. A pressed lock protects manual Studio swaps only. A locked catalogue product remains purchasable.
- Reserve a stable area below the video for the live transmission disclosure and session progress. Show only progress from received events. Keep the paid photo processing disclosure next to the controls.
- Reserve the Rose wash for the preview and owned labels. Use object-fit contain and panel-relative image height so the full generated frame fits inside the try-on panel. Keep comparison and download actions alongside the desktop preview. Collapse reference options when a result is ready. Save Look downloads the existing image locally on explicit click.
- Keep the Studio bag button and count in the sticky header. Position the 388 px drawer below that header as an overlay capped at viewport width. Opening or closing the drawer must not reflow the Studio or clear a quote. Keep manual dismissal independent of incoming updates for the same bag revision. Keep the header and checkout footer visible around one scrolling list. On very short screens allow the entire drawer to scroll. Show sandbox limits once, distinguish estimated prices from a verified total, and require explicit on-screen confirmation.
- Keep safe, actionable errors visible. Log only sanitized diagnostic codes, request IDs and route templates. Never log media, credentials or raw provider responses.

Keep text contrast at least 4.5 to 1 for normal text and 3 to 1 for large text. Use Charcoal or Burgundy over light surfaces. Give every icon control an accessible name, tooltip and visible keyboard focus. Use pressed, disabled and live status semantics. Pair state colors with shapes or text. Respect reduced motion and verify keyboard access, layout at narrow widths and full-image visibility on desktop.

## Confirmed style preferences

Use one internal profile navigation with six labeled controls. On desktop keep the sidebar and save footer stationary while the form pane scrolls. On narrow screens use a horizontal tab strip. Use catalogue photos for the first three aesthetic tiles, with visible text and selection marks. Use named, pressed color swatches from the existing merchandise palette. Distinguish unsaved edits from confirmed memory. Keep privacy settings and the save action accessible independently of content length.

## Stage 3 release

Keep the existing six profile controls. Account & Privacy contains Privacy & Data. Save outfit and Save try-on persist separate account copies. Download saves a device copy. This supersedes the previous Save Look download label. See [Responsible AI](RESPONSIBLE_AI.md).
