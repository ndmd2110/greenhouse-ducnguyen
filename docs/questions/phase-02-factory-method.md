# Phase 2 — Factory Method questions

**Pattern / focus:** Factory Method.

## A. Pattern

1. State the intent of Factory Method in plain language. What problem appears when callers scatter `new` / constructors (or a growing `if type == ...`) across the application?

> [!NOTE]
> **Your answer**
>
> Factory Method is object instantiation to subclasses or dedicated creators. Scattering blocks duplicating default settings in the whole code base and break the open/close principle everytime new type is added

2. Name the main participants of Factory Method (**product**, **concrete product**, **creator**, **concrete creator**, **client**). For each, give one sentence: what it is responsible for.

> [!NOTE]
> **Your answer**
>
> Product: define the common interface or data shape for created objects  
> Concrete product: implements the product interface for a specific variant  
> Creator: declare the factory method interface for creating products  
> Concrete creator: MoistureSensorCreator and LightSensorCreator, each one builds one specific sensor with its own device_type and default config  
> Client: the SensorService, it asks the registry for the right creator and never builds MoistureSensor / LightSensor itself

3. How do you add a **new product variant** when creators are polymorphic (new class + registry entry) versus when creation lives in one shared `if/elif` function? Why does that difference matter for extension?

> [!NOTE]
> **Your answer**
>
> With polymorphic creators you just add a new creator class (for example a TemperatureSensorCreator) and one line in the registry. The old creators and the service don't change at all.  
> With one shared if/elif function you have to open and edit that same function every time, so it keeps growing and every new type can break the types that already worked.  
> This matters because the code stays open for extension but closed for modification, and each sensor's defaults stay in their own class.

## B. This phase of the application

4. In this lab, what is the **product** and what are the **concrete creators**? Why must the API handler (or sensor service) go through a creator/registry instead of constructing `MoistureSensor` / `LightSensor` itself?

> [!NOTE]
> **Your answer**
>
> sensor entity, the concrete creators are MoistureSensorCreator and LightSensorCreator. the api/service uses the registry so http route can stay thin and decoupled from domain default config

5. `POST /api/sensors` accepts a short `type` key such as `"moisture"` or `"light"`, while the stored/returned field is `device_type` (for example `moisture_sensor`). Why are those two fields different? Who decides the stored `device_type` and `default_config`?

> [!NOTE]
> **Your answer**
>
> the request type is an input alias, while device_type is the stored identifier. the concrete creator decide both device_type and default_config

6. Why is there a single `devices` table with `role="sensor"` instead of a dedicated `sensors` table? What later phase does that choice prepare for?

> [!NOTE]
> **Your answer**
>
> a single table holds shared metadata for all components. this will be in phase 3, where actuators will share the same table using role="actuator"

7. What should happen when the client posts an **unknown** `type`? Where should that rejection be decided (registry/service vs router constructing a concrete class anyway)?

> [!NOTE]
> **Your answer**
>
> the api return a 400 error. error happen when registry lookup step before any entity construction or database write happens

## C. Compare, contrast, and scenarios

8. Contrast Factory Method with a **simple factory** (one function full of `if type == ...`). When is the simple factory “good enough,” and why does this phase still want polymorphic creators?

> [!NOTE]
> **Your answer**
>
> A simple factory puts all creation logic into one central function with an if/else block, which works fine for small projects that don't change often. However, Factory Method splits each type into its own creator class. We use polymorphic creators in this phase so each sensor's default configuration stays isolated, allowing us to add new sensor types later without editing an ever-growing conditional function.

9. Contrast Factory Method with **Abstract Factory** (Phase 3). Factory Method answers which question? Abstract Factory answers which different question? Why is Factory Method enough for Phase 2 sensors?

> [!NOTE]
> **Your answer**
>
> Factory Method answers: "How do I create one specific type of object without hardcoding its class?" Abstract Factory answers: "How do I create whole suites of related objects that need to work together?" Factory Method is enough for Phase 2 because we are only building standalone sensors, not paired families of hardware.

10. A classmate puts SQLAlchemy session commits (or FastAPI request parsing) **inside** a concrete creator. Why is that a trap? Where should persistence and HTTP stay instead?

> [!NOTE]
> **Your answer**
>
> This makes it impossible to unit test creators without running a live database or API context.
