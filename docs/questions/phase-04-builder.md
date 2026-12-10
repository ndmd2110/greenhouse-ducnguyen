# Phase 4 — Builder questions

**Pattern / focus:** Builder.

## A. Pattern

1. State the intent of Builder in plain language. Why does construction of a complex object need **stepwise assembly** and **validation at the end** (`build()`), instead of a telescoping constructor or a half-filled dict written straight to the database?

> [!NOTE]
> **Your answer**
>
> Intent: Builder lets you construct complex objects step-by-step instead of using messy, giant constructors.
>
> Why stepwise + validation: It ensures that an object is only created and saved once it's fully complete and valid, preventing broken or half-filled data from ever touching the database.

2. Name the main participants (**product**, **builder**, **optional director**, **client**). Until `build()` succeeds, is the intermediate object a finished domain product? Why does that distinction matter?

> [!NOTE]
> **Your answer**
>
> Participants: Product, builder, optional director, and client.
>
> Is it finished: No, the intermediate object is just a work-in-progress state inside the builder. This matters because it keeps invalid, half-baked objects away from the core domain logic until they pass validation.

3. List at least three kinds of invalid configuration a location/zone `build()` should reject in **this** lab (name, zones, moisture thresholds). Why must those rules live in the **domain** builder, not only in the HTTP layer?

> [!NOTE]
> **Your answer**
>
> Three things to reject: Empty location names, missing zones, and invalid/inverted moisture thresholds (like low >= high).
>
> Why domain builder: So the validation rules live safely in the core code and can be used anywhere (like in unit tests), rather than being accidentally trapped only in the FastAPI/HTTP layer.

## B. This phase of the application

4. What aggregate does the builder produce (location plus zones)? Why does this course use **`location_id`** (and never `greenhouse_id`) as the name for that scope?

> [!NOTE]
> **Your answer**
>
> Aggregate: It builds a Location aggregate containing a name and its tuple of zones.
>
> Why location_id: Because "location" is our actual technical resource name in the database/code architecture, keeping things consistent instead of making up outside terms like greenhouse_id.

5. Describe the path from API request to persistence: DTO → builder steps → `build()` → repository. What must **not** be persisted if `build()` raises `ConfigurationError` (or equivalent)? Why does assigning a device wait until the zone row exists, and why does the client send only `zone_id`?

> [!NOTE]
> **Your answer**
>
> Path: Request turns into DTO, feeds into the builder, validates via build(), and the repository saves it.
>
> What not to persist: Absolutely nothing should be saved if build() fails. Device assignment waits for the zone row because the zone needs a database ID first; the client only sends zone_id so it can't tamper with or mismatch the location.

6. Saving a location and its zones must be **one transaction**. What goes wrong if the location row commits and a later zone insert fails? How does that relate to “no half-built aggregates in the database”?

> [!NOTE]
> **Your answer**
>
> What goes wrong: You'd end up with an orphaned location in the database with zero zones.
>
> Relation: Doing it in one transaction ensures atomicity so you never end up with broken, half-built data.

7. The configuration wizard UI collects fields in steps. How does that UI map to Builder without turning React (or the HTTP handler) into the place that owns domain validation?

> [!NOTE]
> **Your answer**
>
> How it maps: The React UI just gathers user input step-by-step and sends it as a standard JSON request. The backend takes that payload, feeds it to the builder, and lets the domain handle the actual validation rules safely.

## C. Compare, contrast, and scenarios

8. Contrast Builder with Factory Method and with Abstract Factory. Which pattern answers “which type?”, which answers “which matching kit?”, and which answers “how do we assemble one **valid whole** in steps?”

> [!NOTE]
> **Your answer**
>
> Factory Method: Answers "which type?" (creates one item).
>
> Abstract Factory: Answers "which matching kit?" (creates a family of items).
>
> Builder: Answers "how do we assemble one valid whole in steps?" (builds a complex object step-by-step with configuration rules).

9. Fluent method chaining (`builder.add_zone(...).build()`) is a coding style. Why is a fluent interface **not** the same thing as the Builder pattern?

> [!NOTE]
> **Your answer**
>
> Fluent chaining is just a syntax trick (returning self so you can string dot methods together). The Builder pattern is specifically about the logic of step-by-step construction, encapsulation, and validation.

10. A classmate validates thresholds only in FastAPI / Pydantic and leaves `build()` empty. Another mutates builder fields after `build()` while treating the product as immutable. Explain why each is a trap.

> [!NOTE]
> **Your answer**
>
> Pydantic-only validation trap: It traps your business rules in the API layer, breaking code reusability if you try to use the builder outside of HTTP (like in backend unit tests).
>
> Mutating after build trap: It breaks immutability and can let invalid changes slip past your validation checks after the fact.
