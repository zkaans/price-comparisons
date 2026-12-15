# Course evidence | Member 2

| Concept | File and symbol | Purpose, mechanism and demonstration |
|---|---|---|
| Encapsulation and abstraction | repositories/interfaces.py Repository, repositories/mock.py MockRepository | Protocol describes required behavior. Private maps and deep copies keep callers outside the critical section. Show a purchase before and after a live change. |
| Inheritance, composition, polymorphism and injection | core/meta.py BaseService, main.py lifespan, services/catalog.py ProductService | Services inherit common constructor state. Lifespan injects either repository into the same classes. Show test_adapter using both paths. |
| Collections | algorithms/prices.py normalize, sockets/hub.py WebSocketManager, services/orders.py OrderService | Lists preserve output order, dictionaries index IDs, sets detect duplicate checkout lines and tuple keys break price ties. Demonstrate a repeated listing and two tabs. |
| Search and ranking | services/catalog.py search, algorithms/prices.py cheapest, compare, top_k | Filter metadata before reading offers. Compare listing 13 with 12. A lower unavailable price cannot win. |
| Timing | algorithms/performance.py benchmark | Same generated input, equality assertion and repeated median per method. Run the command below. |
| Virtual environments | requirements.txt and README quick start | Separate interpreter dependencies from other projects. Show python -m pip check. |
| Function decorator | core/meta.py timed | At definition time wraps sync or async functions with functools.wraps. Each invocation records elapsed time in finally without arguments. Call prices and inspect the server log. |
| Class decorator | core/meta.py register_service | After class creation stores the class by unique ID. Lifespan constructs each registered class. Inspect /health. |
| Metaclass | core/meta.py ServiceMeta | ABCMeta subclass checks class namespace before returning the class object. Test a malformed subclass in test_adapter. |
| Threads and queue | sockets/tcp.py TCPServer, sockets/workers.py AlertWorker, main.py lifespan | Blocking socket reads and repository operations run off-loop. Queue decouples producer from consumers. Stop event, task_done, queue join and one sentinel per worker stop them cleanly. Run test_atomic_claim_and_shutdown. |
| Synchronization and races | sockets/workers.py Counter, repositories/mock.py atomic, tests/test_concurrency.py | Lock protects increments. RLock permits nested lookups while keeping validation and updates together. Barrier forces two reads before either unsafe write, yielding 1 versus 2. The GIL cannot guarantee a multi-step invariant. |
| Encoding | schemas.py Money, core/security.py sign, services/orders.py export | Pydantic emits fixed decimals and ISO times. PyJWT signs Base64URL segments. CSV uses a per-request text buffer, quoted cells and UTF-8 BOM. Show the exported rows. |
| TCP | sockets/tcp.py serve, process | A byte stream needs framing. Buffer until LF, decode UTF-8, parse JSON and validate secret and Event. Run test_tcp_offline. |
| WebSockets and asyncio | sockets/hub.py connect and send, sockets/workers.py run | Browser connection receives push messages without polling. run_coroutine_threadsafe submits writes to the owning loop. Per-connection locks serialize sends. Run test_routing. |

Member 3 owns extensive algorithm experiments and database transactions. Member 4 owns web scraping, multiprocessing, statistical analysis and data science. Those team deliverables are outside this package.

## Complexity and measurements

Let n be listing count and k the requested eligible result count. Average dictionary lookup is O(1). Normalization takes expected O(n) time and O(n) space. The last row per listing ID wins. Minimum scans O(n) time and O(1) extra space. Ranking by price and ID via sorted takes O(n log n) worst-case time and O(n) extra space. Heap selection uses O(n log k) time for 1 < k ≤ n and O(k) auxiliary space, with a linear minimum for k=1. Percent difference is 100 × (price / best − 1) only for valid positive eligible prices. The full comparison endpoint still sorts all rows because callers need the complete list.

For p products and m matched candidates, search scans metadata, loads each matching offer collection, then sorts up to m rows in O(m log m). Text search also depends on field lengths. The mock scans all L offers per candidate, so that part can cost O(mL). MySQL calls can suffer from repeated query latency. Chart sorting is O(h log h) for h history points. CSV buffers the output in memory proportional to exported bytes.

Run `python -m backend.algorithms.performance` from the root. See benchmark.csv for measured milliseconds per call on this Linux CPython 3.12 run. Seed 42, five batches of three calls, median batch divided by three. Dataset generation and normalization are excluded. For n=50,000 and k=5 the sort took 65.6584 ms and heap selection 7.9150 ms. At n=100 and k=50 sorting won at 0.0259 ms versus 0.0454 ms. Small samples and large k can make heap overhead outweigh its benefits. These are selection timings, not whole-request latencies.
