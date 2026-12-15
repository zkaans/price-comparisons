# Member 1 | PriceWise integration

Reviewed repository main at `bdee6ebcde41c42e39ac65a4e78a7b15b1ff2c02` and the JavaScript bundle served by https://price-comparisons-cyan.vercel.app. App.tsx uses a search alert and category state, Auth.tsx compares plaintext browser records, and Dashboard.tsx holds six sample products, locally stored orders, a three-product selection and in-memory alerts. No persistent cart or backend integration was found in those screens. This package preserves them.

Set `VITE_API_BASE_URL=http://127.0.0.1:8000` in the frontend's .env.local and restart Vite. Copy client.ts to src when integrating. Use a publicly reachable HTTPS URL and WSS for a hosted frontend. Localhost refers to each visitor's device. Add exact browser origins to the server. Do not expose TCP, server keys or the mock admin password.

## Wire format

All paths are relative to the base URL. Send Accept application/json or the browser default. Bodies use Content-Type application/json. For user and admin rows send Authorization with value `Bearer <access_token>`. Public requests omit it. No cookies. No parameters or body unless listed. All IDs are positive integers. Output prices and percentages are decimal strings, dates are timezone-aware ISO 8601. Use decimal strings on input to avoid floating point rounding. A successful body is JSON unless specified. See /docs for live models and /openapi.json for field constraints.

All endpoints can return 500 on unexpected failure, database operations 503 on unavailability, inputs 422 on validation errors and protected endpoints 401 for missing, expired or invalid tokens. Admin calls can return 403. Errors use `{"detail":"Order not found"}`. Treat 404 on private records as unavailable.

| Method and path | Access | Input | Success | Other errors |
|---|---|---|---|---|
| GET / | public | none | 200 name, docs | — |
| GET /health | public | none | 200 status, mode, workers, processed, services | — |
| POST /auth/register | public | email, password (10–128, nonblank) | 201 User | 409 duplicate |
| POST /auth/login | public | email, password | 200 access_token, token_type bearer | 401 credentials |
| GET /auth/me | user | none | 200 User | — |
| GET /categories | public | none | 200 array of id, name | — |
| GET /products | public | query below | 200 items Product[], total, page, page_size | 400 inverted range |
| GET /products/{product_id} | public | path | 200 Product plus specs and listings | 404 |
| GET /products/{product_id}/prices | public | k=3, 1–100 | 200 cheapest, listings, top | 404 |
| GET /products/{product_id}/history | public | days=30, 1–3650 | 200 Point[] | 404 |
| POST /orders | user | `{"items":[{"listing_id":12,"quantity":2}]}` | 201 Order | 404 listing, 409 unavailable |
| GET /orders | user | none | 200 own Order[] | — |
| GET /orders/{order_id} | user | path | 200 own Order | 404 |
| PATCH /orders/{order_id}/status | admin | `{"status":"CONFIRMED"}` | 200 Order | 404, 409 transition or conflict |
| GET /orders/export | user | none | 200 text/csv attachment orders.csv, one row per line | — |
| POST /alerts | user | `{"product_id":1,"target_price":"45000.00"}` | 201 Alert | 404, 409 pending duplicate |
| GET /alerts | user | none | 200 own Alert[] | — |
| DELETE /alerts/{alert_id} | user | path | 204 empty | 404 |
| PATCH /dev/listings/{listing_id} | mock admin only | `{"new_price":"44999.00"}` | 200 Event per scraper contract, without secret | 404 |

Product query fields combine with AND. `search` matches a case-insensitive substring of name, brand or model, `brand` is exact ignoring case, `category_id` is numeric. `min_price` and `max_price` bound the cheapest available listing inclusively. `sort_by` accepts id (default), name, price_asc or price_desc. `page` starts at 1 and `page_size` defaults to 20 with a maximum of 100. Products without an eligible offer have null min_price and cheapest. They sort last by price and fail any price filter.

| Model | Fields and display rules |
|---|---|
| User | id, email, role (user or admin). Registration rejects role and name. Keep profile-only fields separate pending a team schema decision. |
| Product | id, name, brand, model_code, category_id, category string, image_url nullable, description, min_price, available, cheapest Listing or null |
| Listing | listing_id, store_id, store, url, current_price nullable, in_stock, is_active, available, difference_pct nullable relative to the cheapest eligible price. All listing rows sort by price, invalid prices last. Only top and cheapest exclude unavailable rows. |
| Point | listing_id, store, price, recorded_at. Split chart series by listing_id and retain ascending time. |
| Order | id, created_at, status, total_amount, items containing listing_id, product_name, store, quantity, unit_price, line_total. Combine duplicate listings before checkout, 1–100 lines and 1–1000 units per line. |
| Alert | id, product_id, product_name, target_price, is_triggered. One shot, evaluated on the next event. |

## Adapt the screens

Replace registeredUsers and currentUser storage with the helpers below. Remove the old plaintext records on migration, and never upload them. Keep tokens in memory. Clear per-user display state on logout. Use the category name to look up its ID, omitting Tümü. Map low/high/name to price_asc/price_desc/name. The UI compares up to three different products locally. The prices API compares stores for one product. Keep a cart of listing IDs and quantities. Disable checkout for unavailable offers.

```ts
import * as api from './client'
await api.register(email, password) // signup only
const user = await api.login(email, password)
const page = await api.search({search:'iphone', category_id:'2', sort_by:'price_asc'})
const cards = page.items.map((p: any) => ({
  ...p, price: p.min_price === null ? null : Number(p.min_price),
  store: p.cheapest?.store ?? '—', image: p.image_url ?? '📱'
}))
const offers = await api.compare(1)
const points = await api.history(1, 30)
if (offers.cheapest) await api.checkout([{listing_id:offers.cheapest.listing_id, quantity:2}])
const purchases = await api.orders()
await api.createAlert(1, '45000.00')
const ws = api.listen(console.log)
await api.download()
```

Use Number only for presentation. Render image URLs via an img element and fallback glyphs as text. Format order IDs as PW- plus id, and dates with toLocaleDateString('tr-TR'). Render each line and the order total once. Map PENDING and CONFIRMED to Hazırlanıyor, SHIPPED to Kargoda, DELIVERED to Teslim Edildi and CANCELLED to İptal Edildi. Hide the current customer cancel action. Only admins can change status. Map alert fields to productId, productName, targetPrice and show is_triggered on reconnect.

## WebSocket

Connect to ws://127.0.0.1:8000/ws/alerts from an allowed browser origin. Send the raw JWT as the first text frame within five seconds. Never include it in a URL. Wait for `{"type":"ready"}`. Invalid origins fail the handshake. Invalid authentication or expiry closes with 1008. On reconnect fetch GET /alerts and register a fresh socket. Close it when leaving the dashboard. Multiple tabs can receive the same alert. Deduplicate display by alert_id.

```json
{"type":"price_alert","alert_id":5,"product_id":1,"product_name":"iPhone 17","target_price":"45000.00","current_price":"44999.00","message":"The product reached your target price."}
```
