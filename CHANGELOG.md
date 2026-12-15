# Changelog

## 0.30.0

Journey fixes from the staging dry run. Stripe stays sandbox only. This does not merge.

- The Samples tick is saved with the product. A closed sample request stays inside the Creatr menu.
- Checkout without an operator name shows a branded page with the menu.
- A new Creatr with categories is matchable. Seed handles such as @ross_test_creator are left out of match lists.
- Billing is in both menus. The plan paragraph follows the picked plan. Growth is free until 20 January 2027, then PILOTGROWTH at A$39.50 a month for 3 months, then A$79. The extra "ex GST" is gone.
- Creatrs start at Contributr. Influencr is 5 confirmed sales, Trendsettr 15, Headlinr 40. A drop has one month's notice and moves one tier at a time. The invite email matches.
- User-facing creator wording says Creatr. Match cards show a handle, categories, a followers band and a plain label. Duplicate matches are removed. Statements say Coming soon once. Pays on time and Top seller appear only when earned.
- The admin pilots notice says staging sends through Resend when it is configured.
- Authenticator setup has a QR code and a phone link, and reloading the page shows the setup again.
- A missing authenticator code keeps the email on the sign-in form.
- An unsubscribe link asks before it opts the address out, and the address can opt back in.
- A new supplier Home is short. The review form is on its own page, and only when a month was missed.
- Listing Studio stays out of the menu when the image and text services are not configured.
- Supplier tabs are Home, Catalogue, Collabs, Samples and Menu. Creatr tabs are Home, Matches, Links, Statements and Menu. Creatrs have My samples. Help is hello@plantr-collab.com.
- A Creatr sample request emails the supplier. The accepted email names the product and links to My samples. Transactional mail uses the branded template.
- Reloading authenticator setup keeps the same key until it is confirmed or started again. Sample rows show the product name. What it is and Who it is for are saved. The catalogue CSV has a samples column.
- After opting out, the page shows the confirmation and an opt-back-in link. Pilot checkout is free until 20 January 2027, then PILOTGROWTH at A$39.50 for 3 months, then A$79. Creatr plans are also free until 20 January 2027.

## 0.29.0

Security and privacy. Stripe stays sandbox only. This does not merge. Passkeys wait for a later batch.

- The date-of-birth field is gone. Sign-up uses a separate tick, "I confirm I'm 18 or over", stored as age_confirmed and age_confirmed_at. Supplier forms also keep a separate team 18+ tick and the terms tick. Staging never had a date-of-birth column; the migration still drops one if it appears.
- Passwords are Argon2id. Password-only sign-in needs 15 characters, or 8 when an authenticator app is on, up to 128, including spaces. Breached passwords are blocked with the Have I Been Pwned range API, which fails open. Plantr, Collab, and the email name are blocked. Old hashes rehash on login.
- Sign-in failures are limited per account in the database as well as per IP. Reset links for suppliers and Creatrs work once, expire in 30 minutes, are rate-limited, and end existing sessions. A new device sends an email. Sessions last 12 hours.
- An authenticator app is required for supplier accounts, seller teammates, and admins, and before a Creatr changes payout details. Recovery codes are included. There is no SMS.
- Sales CSV storage keeps only the order id, date, product or SKU, quantity, amount, code or link, and currency. Sample addresses have a privacy notice, are cleared when declined, cancelled, or unused for 30 days, and each view is logged. The cookie banner no longer names Meta or TikTok, and /cookies is a draft page. The pilot supplier cap is 30. Admin view-as is in the audit log. Listing Studio scenes say AI-generated. Team invites are stored in the database. / is a branded page for signed-out visitors and sends signed-in people home; /health is the JSON status. The privacy contact is privacy@plantr-collab.com.

## 0.28.0

TikTok Shop is not open in Australia, so public copy leads with hand-picked matches and the supplier's own store. Stripe stays sandbox only. This does not merge.

- The supplier line on the page is "Find, agree and manage every collab in one place. No cut of your sales." The approved line said "track"; commission tracking is not live, so the display says "manage". Ross should confirm that word.
- TikTok Shop is not offered as a way to pay a collab in Australia. The stored value stays in the database. Settlement copy still says Coming soon.
- Supplier and Creatr pages and both invite emails add a support line. Headlines and straplines are unchanged.
- A draft FAQ about TikTok Shop affiliate programs is off unless FAQ_SHOP_ENTRY is on, and only on staging. It is labelled DRAFT.
- A product can be tagged sold via own site, Shopify Collabs, or Amazon.com.au.
- The pilot check-in asks three yes / no / unsure questions and the admin survey CSV includes the answers.
- Influencr Creatrs sort above Contributr after match score, and their sample requests sort first in the supplier inbox.

## 0.27.4

Each UAT email keeps its own set, and a reset rebuilds that set. Stripe stays sandbox only. This does not merge.

- `/admin/uat?email=` shows that set, including the invite links before anything is sent. Create never sends. Send invite is a separate click.
- Reset UAT set deletes that email's shop products, Creatr, and test data, then creates a fresh set with the new first name, brand, and Creatr name. The catalogue starts empty.
- The Creatr profile heading uses the Creatr name. That name is stored on the Creatr and in the profile.

## 0.27.3

The staging test admin can sign in. Stripe stays sandbox only. This does not merge.

- Off production, POST /admin/login accepts STAGING_TEST_ADMIN_EMAIL, checks that row's password hash, and issues the session for that email. Admin pages accept the session.
- Production still accepts only ADMIN_EMAIL. A wrong password is rejected. Forgot password is unchanged.

## 0.27.2

UAT invites take a first name, a shop name, and an optional second Creatr email. Stripe stays sandbox only. This does not merge.

- The admin form has First name, Brand / shop name, and Creatr email (if different). Those values are used for the shop and both emails. One address can still own both roles.
- A missing first name uses the greeting "Hi there" and the Creatr subject "Your Plantr Collab invite".
- `STAGING_TEST_ADMIN_EMAIL` and `STAGING_TEST_ADMIN_PASSWORD` create or update an admin on startup when the app is not production. The password is stored hashed and is not logged. Production ignores the vars.
- `GET /health` returns the same status and version as `/`.

## 0.27.1

UAT invites use the approved supplier and Creatr copy. Stripe stays sandbox only. This does not merge.

- Each invite is the approved HTML and text. The subject is the title and the preheader is the hidden preview line. A missing first name is "Hi there".
- Invites are sent from Ross at Plantr Collab, using the RESEND_FROM address, with Reply-To hello@plantr-collab.com. Both names are configurable.
- The opt-out link records the address. The test-environment line is omitted on production.

## 0.27.0

UAT invites are branded HTML with short https links, and the supplier uploads the sample catalogue. Stripe stays sandbox only. This does not merge.

- The invite copy sits in one template (subject, preheader, headline, body, button labels, footer). Send invite delivers two emails, a supplier invite and a Creatr invite, each with one button. Each email keeps its own Resend id and status. A failed one can be retried on its own.
- Invite paths are short, expire, and need an absolute https site address. A bad link is a branded page.
- The CSV template is the three homeware rows. A UAT set does not insert those products. A signed-out template request shows sign-in. Excel uploads get a page error, not raw JSON.
- Old journey paths redirect. Browser 404s are branded. The UAT Creatr profile shows audience 45,000.
- Admin can create a set without sending email. A different email starts a new set. Plantr and Alembic logs go to stdout.

## 0.26.3

UAT invites are marked sent only when Resend accepts them. Stripe stays sandbox only. This does not merge.

- The Resend request sends a PlantrCollab user agent and JSON content type.
- A failed send logs the HTTP status and the Resend error name, not the key or the message body.
- The UAT page says the invite failed and keeps the set unsent, so a new press can try again. A press that already succeeded is not sent twice.
- Sets marked sent without a Resend id, including the 8:16pm staging press, are cleared on migrate.

## 0.26.2

Creating a UAT set no longer needs a shop that already exists. Stripe stays sandbox only. This does not merge.

- One email creates the homeware supplier, the sample catalogue, the supplier login, and the Creatr (audience 45,000). The set is stored in the database and reused.
- The UAT screen has one button, Create and send invite. A second press of the same form does not send a second email. The page shows when the invite was sent, in words rather than a raw error.

## 0.26.1

Admin sign-in can send a single-use password reset. Stripe stays sandbox only. This does not merge.

- Forgot password on /admin emails a 30-minute link when the address is an admin account, and shows the same message either way.
- The new password uses the existing rules, then the link and older admin sessions stop working.
- After sign-in there is a UAT link. A signed-out visit to /admin/uat returns to /admin.

## 0.26.0

Terms pages, commission statements, transactional match and sample emails, story frames, content kits, an 18 or over check for every account, and a staging-only UAT walkthrough. Stripe stays sandbox only. This does not merge.

- Logged-out legal pages say Draft — pending legal review. Logged-in UAT and admin readers see the draft under DRAFT — NEEDS LEGAL REVIEW (NOT BINDING). Draft acceptances are labelled UAT test acceptance and are not binding.
- Staging sends X-Robots-Tag: noindex and robots.txt Disallow: /. Production is unchanged.
- All users must be 18 or over. Sign-up, invites, seller teammates, and UAT accounts need a date of birth and a confirmation.
- Statements are listed for suppliers and Creatrs, with CSV download. The monthly run is idempotent and can be triggered by an admin. A statement-ready email is transactional.
- Captions put #Ad at the start. The post tick says Labelled #Ad at the start (gifted samples count as advertising).
- UAT_MODE is staging only. An admin enters one email, creates both accounts, and presses Send invite before any email goes out.

## 0.25.0

Creatrs can request a product sample, and suppliers approve, ship, and track the post. Depends on the Listing Studio pull request. Stripe stays sandbox only. This does not merge.

- The address is hidden until the supplier approves, and it is removed 30 days after delivery.
- The post is due 14 days after delivery, or 7 to 30 days if the supplier sets that. The portal reminds the Creatr at 7 days and 2 days, and shows overdue. A gifted post needs a tick for #Ad or gifted.
- Approved Listing Studio scenes, hooks, and the supplier's link or code sit on the sample page.

## 0.24.0

Listing Studio can draft positioning and scenes, check the product, and wait for supplier approval. Stripe stays sandbox only. This does not merge.

- Text uses xAI when `XAI_API_KEY` is set. Scenes use Google nano-banana-2 on Replicate when `REPLICATE_API_TOKEN` is set, with xAI image edit as the backup.
- A failed product check retries twice, then the backup, then an admin hold. Product-inaccuracy rejections are free. The first brand or positioning change is free. Later changes use an image credit.
- Missing keys show "Generation unavailable". A global cap defaults to A$20 a day. Keys are not logged.

## 0.23.0

Shared visual system for the portal, matched to the signed-off v10 prototype. Stripe stays sandbox only. This does not merge.

- One stylesheet, self-hosted fonts, and the Plantr Collab wordmark on supplier, Creatr, landing, privacy, and admin pages.
- Sign-in errors are plain HTML, with a show-password control. The 5-attempts-in-15-minutes limit is unchanged.

## 0.22.0

Supplier notes and Listing Studio. Creatr tiers stay Creatr-only. Stripe stays sandbox only. This does not merge.

- Top seller is 20 or more confirmed sales through 5 or more Creatrs in the last 3 months, and Pays on time. It is a badge only.
- Suppliers have no tier screens. Header pills link to "Notes Creatrs may see" and a glossary, "What Creatr tiers mean".
- Listing Studio is priced per product: free in the pilot for up to 4 images and selling tips, then A$4.99 from 20 January 2027. Extra images are A$1.50. The image API stays off.

## 0.21.0

Creatr tiers, match allowances, and supplier badges. Stripe stays sandbox only. This does not merge.

- The Creatr ladder shows only how to reach the next tier, with one progress bar. The quality standard is one line for every Creatr, and a separate line for every supplier. It is not repeated on each tier.
- Two consecutive months below the quality standard (QUALITY_FAIL_MONTHS, default 2) return a Creatr to Contributr, or to Influencr until 20 April 2027 for an invited pilot participant, and remove early access, Pays on time, and Top seller. The first failed month sends an in-app warning and a transactional email when Resend is configured.
- An admin can mark a failure as not their fault (supplier or courier delay, platform error, or other with a note). That excludes the month or restores status, and writes who, when, and the reason. A Creatr or supplier can request a review from Home, which opens an admin queue item.

- Creatr ladder: Contributr, Influencr at 5, Trendsettr at 15, Headlinr at 40 confirmed refund-adjusted sales over a rolling 3 months, from 20 November 2026. Pilot invitees start at Influencr until 20 April 2027. Plans do not buy a tier. 48-hour early access is Trendsettr and Headlinr only. The plan-based first look is removed.
- The elite plan's name on screen is Curatr Pro. The id and Stripe lookup keys stay `elite`.
- Match allowances refresh monthly with no rollover. Membr 4 matches and 3 active collabs. Curatr 12 matches, 4 offers, 6 collabs. Curatr Pro sees every qualifying category match, 12 offers, and 12 collabs. Trendsettr adds 2 active collabs and Headlinr adds 4. Five attributed sales in a month add 3 matches.
- Suppliers do not earn tiers. Creatrs see a Creatr's tier as a selection signal. Suppliers can show "Pays on time" and "Top seller". Top seller is free and earned, and it does not change ranking.
- Non-Shopify suppliers are hidden from Creatrs. Pilot caps are 20 Shopify and 10 non-Shopify. The product cap is not applied during the pilot.
- Listing Studio is stubbed and off. No image API is called.
- Transactional email uses `RESEND_API_KEY` and `RESEND_FROM`, with no reply-to. It covers sign-up verification, password reset, and billing reminders 7 days and 2 days before the first charge and before the Growth step-up.

## 0.19.0

Seller onboarding and a curated catalogue for the pilot. Stripe stays sandbox only: live secret keys are still refused, and this change does not touch Stripe or Railway.

`shops.name` stays the account name entered on the invite. `shops.business_name` is the trading name. It is copied from the pilot application and can be edited. The shop also stores an optional ABN (same checksum as the apply form), an editable primary category, a public website (`store_url`), and the existing Shopify domain.

### Curated catalogue

- A product stores `url` (filled from `attributes.url`, which is still written), `why_chosen`, `value_to_creators`, and an optional `image_url`. There is no image upload.
- The seller form requires why the product was chosen, the value for creators, and a commission. Older products missing why or value show "Complete this product".
- Only a product with all three is offered on Find creators, and only then can a brief be stored for it.
- Starter and Growth no longer block new products at 5 and 50. Those numbers are still written on usage events as `product_limit`. Scale is unchanged: no product cap, 100 matches a month. Campaign and match caps still block, and pilots are still allowed through.
- `CATALOGUE_FEE_THRESHOLD` (default 10) is a warning only. Above it, the products page says extra products may attract a fee after the pilot. Nothing is blocked and nothing is charged. Crossing the threshold writes `catalogue_fee_threshold` once.

### CSV pick-to-import

- A subscribed seller can upload a products CSV (`title`, `url`, `price`, `category`, `image_url`, optional `commission`), up to 500 rows and 1MB, and download a template.
- The preview has nothing ticked. Ticked rows can be saved as drafts (`source=csv`) or finished one by one. Drafts are not used for matching until they are complete.

## 0.18.0

The app version stays 0.18.0, already set on the Shopify order sync branch. This entry is the source-platform and Spark Ads work. Stripe stays sandbox only: live secret keys are still refused, and this change does not touch Stripe or Railway.

### Source platforms

- `source_platform` is `tiktok`, `instagram`, `youtube`, `facebook`, `other`, or `unknown`.
- Each tracked link has per-platform Plantr URLs (`/r/<code>?s=tt|ig|yt|fb|ot`) and a direct seller URL (`?plantr=<code>&s=`). The untagged link still works and records `unknown`.
- A click stores `source_platform`. An order stores `source_platform` and `channel_kind` (`link`, `code`, or `ad`).
- A link sale uses the platform on the click that won the 7-day window.
- A seller can register optional extra codes for the same creator, each tagged to a platform (for example `MIA-TT`). A code sale uses that platform, or `unknown` with the note "code, platform not known".
- Crediting is unchanged: 7-day click window for `/r/` and `pc_ref` links, code beats link, one credit per order. The split does not change amounts owed.
- Sellers can read sales and amounts by creator and source platform for a month (`GET /seller/api/commission/source-report`) and on the statement CSV.

### Direct seller URLs and Spark Ads

- Any tracked link can be issued as the seller's own product URL with `plantr`, `s`, and optionally `c`. TikTok ads use that URL (`?plantr=<code>&s=tt&c=ad`). The Plantr redirect is only an alternative.
- Shopify order sync reads `plantr`, `s`, and `c` from `landing_site`, then `referring_site`. A matching `plantr` code is the click for that order: `c=ad` is TikTok `ad`, otherwise `s` sets the platform and the channel is `link`. The raw URL and buyer details are not stored.
- `collab_spark_ads` stores the code encrypted with `SHOPIFY_TOKEN_KEY`, the post URL, the seller ad destination, `authorised_until` (7–365 days), status (`active`, `expired`, `revoked`), an optional usage note, consent time, and revoke time.
- Only the collab's creator can add or revoke a code. Only that seller and that creator can see the decrypted code. Lists and logs never include it.
- Status becomes `expired` after `authorised_until`. Revoking hides the code and the destination. Past sales stay credited.
- Seller views show: "Boosted posts must keep the creator's ad disclosure. Plantr doesn't run or pay for ads."
