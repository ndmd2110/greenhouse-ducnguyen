# Phase 5 — Adapter questions

**Pattern / focus:** Adapter.

## A. Pattern

1. State the intent of Adapter in plain language. What problem appears when business code speaks a vendor or legacy protocol (odd field names, units, XML, status codes) directly?

> [!NOTE]
> **Your answer**
>
> Adapter changes one interface into another, so two things that don't fit together can still work together  
> It depends on that vendor's strange formats (like odd field names or status codes). When the vendor changes something, or we switch vendors, we have to change and retest our main code

2. Name the participants (**target / port**, **adaptee**, **adapter**, **client**). What does the adapter translate, and what must it **not** decide (business policy)?

> [!NOTE]
> **Your answer**
>
> Target/Port: the interface our app wants to use (for example SensorPort)  
> Adaptee: the vendor tool or raw data source that doesn't match  
> Adapter: connects the two. It uses the port and translates the adaptee's data  
> Client: the part of our app that uses the port

3. GoF distinguishes an **object adapter** (composition) from a **class adapter** (inheritance). Which does modern code prefer, and why?

> [!NOTE]
> **Your answer**
>
> Modern code prefers the object adapter more becasue it holds the adaptee inside it instead of inheriting from it so that makes it easy to swap the adaptee for another one

## B. This phase of the application

4. What is `SensorPort` in this lab, and what normalized value type (for example `Reading`) do adapters return? Why do application services depend on the port rather than on a simulation driver or vendor SDK?

> [!NOTE]
> **Your answer**
>
> SensorPort is the interface that says how to get sensor data. Every adapter returns the same type, a Reading. Services use the port so they don't depend on a specific driver or SDK. They don't care if the data comes from a simulation, a vendor device or MQTT

5. You need three translations onto the same normalized reading: a simulation adapter, a vendor stub, and an MQTT translator that accepts a payload dict. Why is the different raw shape the point of the exercise? How does `source` (`simulation`, `vendor`, or `mqtt`) show which adapter produced the reading, and why must the MQTT translator not open a broker in this phase? Phase 12 may deliver that same dict on a device HTTP route or through an optional broker — why must this phase still not open either transport?

> [!NOTE]
> **Your answer**
>
> Each source gives data in a different shape, and the adapter turns all of them into one "Reading". The "source" field tells us which adapter made the reading, which helps with debugging.

6. Readings are **appended** to `sensor_readings` (history grows). Why not keep only the latest value in memory or overwrite a single row, and which later phase consumes this history? Why do a manual read, the simulation sampler, and (later) MQTT share **one** writer of that table? Why does the sampler skip devices with tracking off and MQTT devices, and why do sensor cards poll the latest stored reading until Phase 12?

> [!NOTE]
> **Your answer**
>
> History: we add new readings instead of overwriting, so we keep the past data for trends, charts and alerts later  
> Single writer: only one place writes to the table, so the rules stay in one place no matter where the reading came from (HTTP call, sampler or MQTT)  
> Sampler filtering: the sampler skips devices with tracking turned off or set to MQTT. MQTT data should come from real messages, not fake ones  
> Polling: sensor cards keep checking for the latest saved reading until Phase 12 adds live updates

7. `POST /api/sensors/{id}/read` runs an adapter, persists, and returns a DTO. What HTTP status is appropriate when the device is missing versus when the adapter fails? Why must the router never see vendor-shaped types?

> [!NOTE]
> **Your answer**
>
> Device not found → 404  
> Adapter or driver fails → 502 (or 500 if it's an internal error)  
> The router should never see vendor types, because that would mix hardware details into the web layer. It should only use DTOs and normalized types

## C. Compare, contrast, and scenarios

8. Contrast Adapter with **Facade**. Adapter changes the **shape** of an existing interface; Facade simplifies **how to use** a subsystem. Give a greenhouse-shaped example of each (Adapter this phase; Facade in Phase 7).

> [!NOTE]
> **Your answer**
>
> Adapter changes the interface of one component so it fits what we expect. Example: turning a vendor sensor's data into a "Reading"

9. Contrast Adapter with **Decorator**. Both wrap an object. What is different about the interface they present to the client?

> [!NOTE]
> **Your answer**
>
> Both wrap another object  
> Adapter gives a different interface  
> Decorator keeps the same interface and adds extra features, like caching, logging or metrics

10. A classmate puts irrigation policy (“if moisture &lt; 0.3 then water”) inside the vendor adapter. Why is that a trap? Where should that decision live instead (later Strategy), and what should stay in the adapter?

> [!NOTE]
> **Your answer**
>
> Putting irrigation policy in the vendor adapter breaks the Single Responsibility Principle. An adapter should only convert data. If we add decisions there it will becomes hard to reuse and test, and the decisions get stuck to the hardware driver
