# Phase 7 — Facade questions

**Pattern / focus:** Facade.

## A. Pattern

1. State the intent of Facade in plain language. What problem appears when every HTTP handler (or every UI screen) repeats the same multi-step dance across repositories and services?

> [!NOTE]
> **Your answer**
>
> A facade gives you a single, clean entry point to a complex subsystem. If every handler had to stitch together repositories and services manually, you'd end up with tons of duplicated code, messy controllers, and logic that's super annoying to maintain or change later.

2. A facade **orchestrates** collaborators. What should it **not** become (a god object that owns all domain logic)? Where should irrigation policy, sensor translation, and persistence stay instead?

> [!NOTE]
> **Your answer**
>
> It shouldn't become a "god object" stuffed with all the core business logic. Irrigation rules and policies belong in domain services or strategy handlers, sensor translation/formatting belongs in adapters, and persistence/DB queries stay in repositories. The facade's only job is to coordinate them.

3. When should you use Facade, and when should you skip it (a single repository call is enough; or you actually need to **translate** a mismatched interface)?

> [!NOTE]
> **Your answer**
>
> Use a facade when a client or handler needs to pull together data from multiple different repositories or services into one payload. Skip it if a single repository call is already enough on its own, or if you actually need to translate a mismatched interface (since handling interface mismatches is an Adapter's job).

## B. This phase of the application

4. What does `GET /api/locations/{location_id}/overview` return? Name the main pieces of the overview DTO: location, assigned device counts, and `zones` (thresholds, assigned devices, and those devices’ latest readings, including `tracking_enabled` and `sampling_interval_seconds`), plus strategy key and last recommendation. Why may those reading rows come from the sampler or MQTT ingest, not only from `POST /read`? Why is overview scoped by `location_id`?

> [!NOTE]
> **Your answer**
>
> It returns the whole dashboard snapshot for a specific greenhouse location: location details, device counts, zones with their thresholds and assigned devices, latest device readings (including tracking flags and sampling intervals), plus the active strategy key and last recommendation. Readings can come from the sampler or MQTT ingest because real devices push data asynchronously rather than just waiting for manual POST /read calls. It's scoped by location_id so we only fetch data for that specific greenhouse instead of querying the whole database.

5. Why does this phase **not** require a new business table? What already exists from Phases 2–6 that the facade only **composes**?

> [!NOTE]
> **Your answer**
>
> We don't need a new database table because we aren't storing any new kinds of persistent data. The facade is just combining existing pieces from earlier phases—like locations, zones, devices, readings, strategies, and recommendations—into one unified response.

6. The overview HTTP handler should call **only** the facade, not reading/strategy/device repositories directly. Why? How does that help tests and later changes to the query shape?

> [!NOTE]
> **Your answer**
>
> Keeping the router clean so it only talks to the facade keeps HTTP handlers thin and focused. It makes testing way easier because we can just mock the facade, and if the underlying query shape or database structure changes later, we only have to update the facade instead of every single route handler.

7. The location selector may use the existing locations list. The Overview cards come from **one** overview fetch, and Refresh repeats that same fetch. Why must the React page not stitch device, reading, and automation calls together to build the same snapshot? How does a new reading or a saved strategy show up on overview without extra frontend glue?

> [!NOTE]
> **Your answer**
>
> If the frontend had to stitch device, reading, and strategy calls together, the UI code would turn into a spaghetti mess and make way too many separate round-trip requests. By having the backend facade return a single neat DTO, a new reading or saved strategy automatically shows up on the next fetch without the frontend needing complex custom glue code.

## C. Compare, contrast, and scenarios

8. Contrast Facade with **Adapter**. One makes an existing interface usable; the other makes a subsystem simpler to call. Which is which, and how do both appear in this greenhouse app (Phase 5 vs Phase 7)?

> [!NOTE]
> **Your answer**
>
> An Adapter makes an existing mismatched interface usable (like wrapping external hardware protocols or third-party APIs), while a Facade makes a complex subsystem simpler to call by grouping multiple calls together. In our app, Phase 5 used an adapter for external/sensor integration, while Phase 7 uses a facade to build the dashboard overview.

9. This phase mentions **N+1** queries. What is an N+1 problem in an overview that lists latest readings for many devices, and what can the facade (or its repository) do about it without putting SQL in the router?

> [!NOTE]
> **Your answer**
>
> An N+1 problem happens when you fetch a list of devices and then make a separate database query for each device to get its latest reading (1 query for devices + N queries for their readings). The facade or repository can fix this by doing a single bulk query (like using a JOIN or an IN clause) to grab everything efficiently without putting SQL directly in the router.

10. A classmate hides every error behind a generic “overview failed,” so a missing location, a DB outage, and a strategy error look the same. Why is that a trap for a facade?

> [!NOTE]
> **Your answer**
>
> That's a trap because it completely destroys debuggability. If a missing location, a database crash, or a bad strategy all return the exact same generic error, it's impossible for the client or developer to tell what actually went wrong, and you lose proper HTTP status codes like 404 vs 500.
