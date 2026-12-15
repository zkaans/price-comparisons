# Presentation rehearsal | Two terminals and a browser

Start with a new mock process. Both terminals should be in the repository root with the environment active. Keep credentials and tokens off the projector.

1. In terminal A run `python -m uvicorn backend.main:app`. Visit http://127.0.0.1:8000/docs. Expand GET /health, choose Try it out, Execute. Show two workers and the service registry. Use the same buttons for the remaining requests.
2. Run GET /auth/me before authorization and show 401. Run POST /auth/register with `{"email":"student@example.com","password":"Demo-pass-123"}` in this disposable demo. Show the user role and absence of a hash. Repeat to show 409.
3. POST /auth/login with those same two fields. Copy only access_token. In Authorize choose HTTPBearer, paste the token without quotes or prefix, authorize and close. GET /auth/me now returns the student.
4. GET /categories, then GET /products with search iphone and category_id 2. Open GET /products/1, its prices with k=2 and history with days=30. Show listing 13 out of stock and listing 12 eligible at 64999.00. Explain why a client must use listing_id.
5. POST /orders with `{"items":[{"listing_id":12,"quantity":2}]}`. Save the returned order ID. Expect 129998.00. Open GET /orders and the specific ID. PATCH its status to CONFIRMED as student and show 403.
6. POST /alerts with `{"product_id":1,"target_price":"45000.00"}`. GET /alerts should show false. Save the student JWT privately. In Swagger log out of Authorize. Log in via POST /auth/login as admin@example.com with MOCK_PASSWORD from backend/.env. Authorize with the new token. PATCH the student's order with `{"status":"CONFIRMED"}`. Try DELIVERED directly to show 409.
7. Switch Swagger authorization back to the student JWT. In terminal B run `python -m backend.watch_demo`. Enter the student email and password at the prompts. Wait for ready. This client uses the same first-frame authentication as client.ts. For a browser demonstration run the Vite frontend at localhost:5173, then use the browser console snippet below on that page.
8. In a third activated terminal run `python -m backend.demo_client --listing 12 --price 44999.00`. Show queued and the student's live notification. The watcher exits after one alert. Refresh GET /alerts to show true. Rerun the client and check that the same alert is not claimed again. GET /health counts processed events, including retries.
9. Check the original order. Its unit_price remains 64999.00. Execute GET /orders/export and use Download file. Explain why order_total repeats on each line and should be counted once per order. Create another alert with a different target and DELETE its ID for a 204 response.
10. Show the timing log for prices, then core/meta.py and main.py. Open tests/test_concurrency.py. Explain how a barrier forces one lost update and how locking prevents it. Run `python -m pytest backend/tests -v` and `python -m backend.algorithms.performance`. Compare two k values. End with Ctrl+C in terminal A and show application shutdown complete.

## Optional browser receiver

Use a trusted local Vite tab and a disposable student token. Review the snippet before executing. The origin of /docs on port 8000 is not in the default allowlist.

```js
const alertsSocket = new WebSocket("ws://127.0.0.1:8000/ws/alerts")
alertsSocket.onopen = () => alertsSocket.send(prompt("Student access token"))
alertsSocket.onmessage = e => console.log(JSON.parse(e.data))
alertsSocket.onclose = e => console.log("Closed", e.code)
```

To reset the example restart mock mode and register again. If demonstrating offline behavior, close the receiver before sending a fresh matching event. Wait for processed to increase and show GET /alerts.
