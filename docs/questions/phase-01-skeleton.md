# Phase 1 — Skeleton questions

**Pattern / focus:** Course intro and an empty-but-running three-tier skeleton (no GoF pattern this phase).

## A. Pattern

1. In your own words, what is a design pattern? What is it *not*?

> [!NOTE]
> **Your answer**
>
> A design pattern is a proven, reusable solution to a problem that keeps coming up in software design. It's like a recipe or template that explains the problem, the idea of the solution and the trade-offs, and it gives developers a shared vocabulary.  
> It is not ready-made code you copy-paste, not a library, and not something you have to use everywhere.

2. Name the three GoF pattern families. For each family, give one-sentence: what kind of design problem it addresses. Then place **Factory Method** and **Strategy** into the correct family.

> [!NOTE]
> **Your answer**
>
> Creational: how objects get created, so the code doesn't depend on the exact class it gets.  
> Structural: how classes and objects are put together into bigger structures.  
> Behavioral: how objects communicate and share the work between them.  
> Factory Method is Creational. Strategy is Behavioral.

3. A teammate wants to add a pattern “because it is on the course list,” even though the feature is small and unlikely to grow. When should you **skip** a pattern? What risk do you take if you apply one too early?

> [!NOTE]
> **Your answer**
>
> Skip a pattern when the problem is small, simple and not likely to change, or when you don't actually have the problem the pattern solves. If you add it too early you get extra classes and indirection for nothing, the code is harder to read and change, and that is over-engineering. A pattern is only worth it when its benefit is bigger than the complexity it adds.

## B. This phase of the application

4. Why does Phase 1 ship a vertical slice that does almost no greenhouse business logic? What does “empty but running” prove that a folder of unimplemented classes would not?

> [!NOTE]
> **Your answer**
>
> Phase 1 is only about proving the whole stack works end to end: React calls the FastAPI backend, the backend talks to Postgres, migrations run and the docs load. "Empty but running" proves the wiring, config, Docker and CORS are correct. A folder of unimplemented classes doesn't prove anything runs, and you would only find setup problems later when they are mixed with real feature bugs.

5. List the four backend layer packages used in this course (`domain`, `application`, `infrastructure`, `interfaces/api`). For each, state what belongs there and give one example of something that must **not** live in `domain`.

> [!NOTE]
> **Your answer**
>
> domain: business rules and entities (Sensor, Zone, state rules, strategies). Must not contain FastAPI routes, SQLAlchemy sessions or HTTP schemas.  
> application: use cases and services that coordinate the work (SensorService, ReadingIngest, the overview facade).  
> infrastructure: technical details like the database, repositories and device adapters (PostgreSQL, MQTT, simulation adapters).  
> interfaces/api: the HTTP layer, FastAPI routers and request/response DTOs.  
> Example of something that must not live in domain: a SQLAlchemy model or a FastAPI router.

6. What does `GET /health` return, and why does it check the database instead of only reporting that the HTTP process is up? Why is API documentation served at `/scalar`, and why is `/docs` disabled?

> [!NOTE]
> **Your answer**
>
> GET /health returns {"status": "ok", "database": "up"}. It runs a small SELECT 1 on the database, because the HTTP process can be up while Postgres is down, and then the app is not really healthy. If the database check fails it returns 503 with "database": "down".  
> The docs are served at /scalar because the course uses Scalar as the one API reference. /docs is turned off so there are not two different doc pages to keep in sync.

7. Phase 1 requires Alembic (or equivalent) with a **baseline** migration and **no** business tables such as `devices`. Why introduce the migration toolchain before any product schema? What would go wrong if you created tables by hand in Postgres and only added migrations later?

> [!NOTE]
> **Your answer**
>
> The migration toolchain comes first so every schema change from day one is versioned, repeatable and the same on every machine. If you create tables by hand in Postgres and add migrations later, your database and the migration files don't match, a classmate or a fresh database can't be rebuilt from the migrations, and later migrations can fail because the tables already exist or look different.

## C. Compare, contrast, and scenarios

8. Explain **dependency direction** in this skeleton: which layers may import which? Why must domain code not import FastAPI, SQLAlchemy, or Pydantic models used as HTTP schemas?

> [!NOTE]
> **Your answer**
>
> Dependencies point inward: interfaces/api -> application -> domain, and infrastructure implements interfaces that the domain defines. Domain doesn't import any of the outer layers.  
> Domain must not import FastAPI, SQLAlchemy or Pydantic HTTP schemas because then the business rules would be tied to a framework and a database. They would be hard to unit test, and changing the web framework or database would mean rewriting the rules.

9. The frontend cannot show a healthy badge. A classmate blames “the patterns.” What should you check first (stack, CORS/proxy, health JSON), and why is that a Phase 1 concern rather than a later pattern concern?

> [!NOTE]
> **Your answer**
>
> First check the basics: is the stack running (docker compose ps, the backend container is healthy), does GET /health return the right JSON when you open it directly, and is CORS / the API base URL correct (the browser console shows a CORS or connection error). It's a Phase 1 concern because it's about wiring and configuration, not about any pattern. Patterns are not even involved yet in a health check.

10. Course completion is at **Phase 12**, not Phase 1. What is still missing after a successful skeleton, and how do later phases add behaviour without rewriting the foundations you laid here?

> [!NOTE]
> **Your answer**
>
> After the skeleton there is still no real business logic: no sensors, devices, locations, readings, automation, commands, alerts or live updates, and none of the 10 patterns yet. Each later phase adds one pattern and one feature on top: new domain classes, a new service, a new router and a new migration, without rewriting the layers, the Docker setup or the migration chain from Phase 1.
