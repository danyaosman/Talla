# Shopify development-store shopping

This milestone authorizes local implementation. The catalog dry run and isolated checks do not establish access to a merchant or prove a Shopify order. Only the founder can approve a dedicated dev store, run the import and click **Confirm demo order**. Do not send credentials in chat.

## Provision the private sandbox

1. In the [Shopify Dev Dashboard](https://shopify.dev/docs/apps/build/stores/development-stores), create a **dev store** in the organization that owns the app. Use AED, an active test inventory location, no real customers, no fulfillment services, no automatic fulfillment and no email, integration or Flow automations. Do not use a live or transferable merchant store. The API checks the exact canonical myshopify.com domain, location, AED and ShopPlan.partnerDevelopment before writes. The founder must check the automation settings separately.
2. [Create an app in the Dev Dashboard](https://shopify.dev/docs/apps/build/dev-dashboard/create-apps-using-dev-dashboard). Create and release an app version with **read_products, read_inventory, read_locations, write_draft_orders, read_orders**. The write scopes include corresponding reads. The installing account needs permissions to manage products, inventory and drafts and set payment terms. Confirm access to order fields for this private app. Install it only on this dev store. No payment, fulfillment, subscription or customer write scope is requested.
3. Find the store's canonical domain under Settings / Domains. Open the test location in Settings / Locations and use the numeric ID in the admin location URL as the suffix of gid://shopify/Location/123456789. Replace the example with the real numeric ID. Copy Client ID and Client secret from the app settings, never a legacy admin token.
4. Append the keys in [the example](../.env.example) to the existing ignored **.env** in the repository root. Preserve GEMINI_API_KEY. Set SHOPIFY_STORE_DOMAIN to the bare lowercase myshopify.com host without a path. Set SHOPIFY_CLIENT_ID, SHOPIFY_CLIENT_SECRET and SHOPIFY_LOCATION_ID. Keep SHOPIFY_MODE=sandbox, SHOPIFY_API_VERSION=2026-10 and SHOPIFY_ALLOW_REAL_PAYMENTS=false. Only after reviewing this store set SHOPIFY_APPROVED_DEV_STORE=true and SHOPIFY_ENABLED=true. Environment variables override file values. Restart the API after changing settings.
5. The backend exchanges credentials on the approved host for a [client credentials token](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/client-credentials-grant). It caches that token in memory and renews before expiry. A 401 or 403 discards its validity. A new user action is required after failure. No credentials go to the browser, Firestore, Live or Director. Requests have timeouts, redirects disabled and no automatic mutation retry.

### Quote permissions

The [protected customer data setting](https://shopify.dev/docs/apps/launch/protected-customer-data) is separate from OAuth scopes. Shopify can deny draftOrderCalculate access to CalculatedDraftOrder even for anonymous sandbox quotes. In Dev Dashboard open Apps > Talla > Settings > Access requests > Protected customer data > Manage. Select Customer data only. For custom apps request access. For development-only testing with an undistributed app apply reasons, complete Data protection details and save. No name, email, phone or address fields are needed. Retry Review order after access is granted. Never substitute a local total for a denied quote.

## Run locally

From the repository root use three separate PowerShell terminals. Stop any older processes using these ports first. On this machine Java 25 is installed under .tools/jdk25. On another machine install JDK 25 on PATH. The project uses its existing .venv and apps/web dependencies.

1. `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\local-firebase.ps1`
2. `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\personal-api.ps1`
3. `$env:NEXT_PUBLIC_PREVIEW='1'; npm.cmd --prefix apps/web run dev -- --port 3014`

Open http://127.0.0.1:3014. Auth uses 9099, Firestore 8086, FastAPI 8015. The [emulator launcher](../scripts/local-firebase.ps1) imports previous exports and exports on graceful shutdown. Use Ctrl+C and wait for export before restarting. Keep .firebase private. An abrupt shutdown can lose emulator records. Before resuming after a crash or restoring an older export, compare outstanding quote tags with Shopify Admin. Do not repeat a possibly successful order. Local emulators are intended for a trusted loopback machine. The backend alone uses the Firestore Admin client. Browser access is denied by the rules. Signing out removes the local anonymous identity and active styling sessions. It does not delete store orders or historical shopping records. Keep the same guest until verification is complete.

## Connect the imported catalogue

Start Firestore first. The personal API launcher refreshes mappings when the sandbox flags are enabled. Restart it after credential changes. For app_not_installed install the released app matching the client ID on the configured store. A refresh warning means the Studio can start but shopping needs attention.

Without --map the matcher works offline. To compare the original CSV and refresh mappings manually run

```powershell
$env:PYTHONPATH='apps/api'; .\.venv\Scripts\python.exe -m talla.shop_catalog --csv "$HOME/Downloads/talla_shopify_import.csv" --map
```

The Python matcher reads [product variants](https://shopify.dev/docs/api/admin-graphql/latest/queries/productVariants) in pages for 30 handles and 98 SKUs. It checks unique SKUs, Size and Color, AED prices, active sandbox tags, tracked available inventory and disabled overselling. It never modifies products, stock or images. Imported physical items may be taxable and require shipping. Use a manual test location with automations disabled. Test inventory is independent of retailer availability. Missing source sizes use Sandbox - Unspecified.

Local Firestore stores shop, location, source digest, sync time, product and variant GIDs, SKU, size, color, price and stock under shopifyStores/{domain}/products/{productId}. Review mismatches before use. Rebuild old bags after changing the import. Quotes and confirmation recheck live data.

## Conversation, bag and approval

The Live Stylist has one shopping_bag tool. Actions are get, add, remove, update, replace, clear and quote. Use unique categories or Talla IDs in items, exclude or owned. For a preview use preview=true. Supply size, integer quantity 1 to 10, or cheaper=true for an alternative. Ask for missing sizes. The Director searches alternatives with other outfit positions locked. Changing a recommendation leaves the bag alone. A bag-only replacement leaves the displayed look and preview alone. Only catalog lines may enter a bag. Retailer stock is always unverified.

The backend owns one current bag per authenticated UID with source session and revision on every line. Firestore last-update-time preconditions serialize changes and prevent concurrent attempts. New looks invalidate the displayed quote. Previous items remain until explicitly changed. A new review binds those items to the current session and rechecks their original source and current constraints. Quotes expire after five minutes. Both original and current budget ceilings apply. Under AED 500 rejects 50000 fils. At most AED 500 accepts it.

[draftOrderCalculate](https://shopify.dev/docs/api/admin-graphql/2026-10/mutations/draftOrderCalculate) supplies the Shopify subtotal, included tax flag, tax, shipping and total. Reject missing or non-AED amounts, discounts, insufficient stock and unexplained differences. Changes to Shopify pricing at confirmation require another review. The authenticated confirmation contains only quote ID, digest and sandbox mode. The server reconstructs the quote and reserves it atomically before [draftOrderCreate](https://shopify.dev/docs/api/admin-graphql/2026-10/mutations/draftOrderCreate). The unique quote tag and talla-championship-sandbox tag link the draft to Talla. No customer, address, media, voice, invoice, fulfillment request, payment credentials or payment gateway are supplied.

The backend saves the draft GID before completion and compares the actual draft lines and totals. The pinned [draftOrderComplete](https://shopify.dev/docs/api/admin-graphql/2026-10/mutations/draftOrderComplete) mutation uses paymentPending=true. Shopify marks this flag deprecated in this version. Do not omit it, use a paid default or upgrade without reviewing the replacement payment-terms workflow. A version mismatch blocks the integration. A receipt requires a completed matching draft, real order GID and name, matching variants, quantities and total, PENDING financial status and fullyPaid=false.

## Manual acceptance and recovery

1. Request a look and optionally a preview. Say “Add this outfit to my bag” or “Add the shirt and trousers only.” Check thumbnails, the quantity count and the selected sizes. Change one size and remove one item. Verify the call remains connected.
2. Ask for the total and say “I'm ready to order.” Compare each item, quantity, size, price and the Shopify total. A voice request cannot confirm. Editing any line requires a fresh review. Missing credentials or inventory must preserve the bag and block submission.
3. For one approved sandbox transaction click **Confirm demo order** once. Verify the order number under Shopify Admin / Orders, including the Talla quote tag, pending payment, items, AED amount and no fulfillment. Inspect Orders / Drafts if needed. Only use Start a new bag after a verified receipt.
4. A timeout or interruption can mean that Shopify already applied a mutation. Refresh the bag and use **Check order status**. This reads the saved draft ID or searches by the unique tag, without another order write. A live submission has a two-minute reconciliation grace period. If there is no unique match, an open draft or a discrepancy, leave it locked. Inspect Shopify Admin and resolve manually with the founder. No automatic replacement draft or completion retry exists.
5. Screenshots in screenshots/shopping-bag.png and screenshots/shopping-quote.png are isolated fixture layouts. They provide no Shopify execution evidence. No real receipt screenshot exists yet.
