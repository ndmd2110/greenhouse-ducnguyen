# Phase 11 — Observer questions

**Pattern / focus:** Observer.

## A. Pattern

1. State the intent of Observer in plain language. What is a **one-to-many** dependency here, and why must the subject notify dependents **without** knowing their concrete classes?

> [!NOTE]
> **Your answer**
>
> Observer lets one object announce that something happened, and every object that subscribed reacts automatically. One-to-many means one event (for example a new reading) can have many listeners (threshold check, alert saving, later the WebSocket). The subject must not know their concrete classes, so we can add or remove listeners without changing the code that publishes.

2. Name the participants (**subject / event bus**, **observer / subscriber**, **concrete observers**, **event**, **publisher**). What does `subscribe` / `unsubscribe` / `publish` (or `notify`) each do? This example’s `EventBus` implements `subscribe` and `publish` only.

> [!NOTE]
> **Your answer**
>
> Subject / event bus: the EventBus, it keeps the list of handlers for each event type.  
> Observer / subscriber: anything with a handler function that reacts to an event.  
> Concrete observers: MoistureThresholdSubscriber and AlertPersistenceSubscriber (and in Phase 12 the DashboardSubscriber for the WebSocket).  
> Event: small frozen data classes like ReadingCreated, ThresholdCrossed, CommandFailed, ActuatorStateChanged, AlertCreated.  
> Publisher: the code that publishes, like ReadingIngest, CommandService and the actuator transition service.  
> subscribe adds a handler for an event type, unsubscribe would remove it (our EventBus doesn't have it), and publish sends the event to every handler subscribed to that type.

3. When should you use Observer, and when should you skip it (only one listener forever; or you need a strict multi-step workflow with guaranteed order)?

> [!NOTE]
> **Your answer**
>
> Use Observer when one thing happening should trigger several independent reactions, and the publisher shouldn't care who listens. Skip it if there will only ever be one listener, then a normal method call is simpler. Also skip it if you need a strict multi-step workflow with guaranteed order and results, because Observer is fire-and-notify and listeners shouldn't depend on each other.

## B. This phase of the application

4. Give at least two **domain events** you publish in this lab, including `reading.created` (only when `tracking_enabled` is true), a threshold-crossed event, command-failed, and `ActuatorStateChanged`. The persistence subscriber stores `state.changed` only when that state is `error`. Who publishes `reading.created`, and why do a manual read, the simulation sampler, and MQTT translation share that one ingest publish? Why must a publisher **not** import the alerts repository or the UI?

> [!NOTE]
> **Your answer**
>
> Events we publish: reading.created (only when tracking_enabled is true), threshold.crossed, command.failed and state.changed (ActuatorStateChanged). The alert subscriber only saves state.changed when the new state is error.  
> reading.created is published by ReadingIngest. Manual read, the simulation sampler and MQTT translation all go through that one ingest path, so the rules (store the row, then publish only if tracking is on) are in one place and every source behaves the same.  
> A publisher must not import the alerts repository or the UI, because then it would be tightly coupled to its listeners and we couldn't add or remove reactions without changing it. It only knows the bus.

5. What does `AlertPersistenceSubscriber` (or your equivalent) do when it handles an event? Name the three stored rows: `threshold.crossed` / `warning` / `Moisture below zone low`, `command.failed` / `warning` / the failure message, and `state.changed` / `critical` / `Actuator entered error`. Why do alerts live in the `alerts` table so the event feed still shows them after a **refresh**?

> [!NOTE]
> **Your answer**
>
> When it gets an event, AlertPersistenceSubscriber turns it into a new active row in the alerts table, and then publishes AlertCreated.  
> The three rows:  
> threshold.crossed / warning / "Moisture below zone low"  
> command.failed / warning / the failure message  
> state.changed / critical / "Actuator entered error"  
> Alerts are saved in the alerts table so they are not lost. If they only lived in memory or in the browser, a page refresh or a backend restart would wipe them. With the table, the event feed just loads them again with GET /api/alerts.

6. The dashboard Event feed **polls** `GET /api/alerts` every 5 seconds in this phase. `services/realtime.ts` is only a **stub**. Why is full WebSocket **not** required in this phase? What should Phase 12 plug into so you do **not** re-implement pub/sub inside socket handlers? Phase 12 subscribes a dashboard socket to this same bus, and the example publishes `AlertCreated` after each insert for that socket.

> [!NOTE]
> **Your answer**
>
> Full WebSocket isn't needed yet because this phase is about the Observer pattern itself: publishing events and saving alerts. Polling every 5 seconds is good enough to show the alerts. In Phase 12 the dashboard socket plugs into the same EventBus as just another subscriber, and AlertCreated (published after each insert) is what it sends to the browser. So we don't rebuild pub/sub inside the socket handler, the socket only forwards what the bus already publishes.

7. Describe the must-demo path: a **tracked** low-moisture reading leads to an alert row that appears in the feed after poll. Which objects collaborate (reading pipeline → bus → subscriber → API → UI), and which object must **not** write the alert directly? What is stored, and what is not published, when `tracking_enabled` is false?

> [!NOTE]
> **Your answer**
>
> A tracked moisture sensor gets a low reading. ReadingIngest stores it and publishes ReadingCreated on the bus. MoistureThresholdSubscriber compares it with the zone's low threshold and publishes ThresholdCrossed. AlertPersistenceSubscriber saves the alert row. GET /api/alerts returns it, and the event feed shows it on the next poll.  
> The reading pipeline (ReadingIngest, the sampler, the router) must not write the alert directly, only the alert subscriber does that.  
> When tracking_enabled is false the reading row is still stored, but ReadingCreated is not published, so no threshold check and no alert happen.

## C. Compare, contrast, and scenarios

8. Contrast Observer with **Facade**. Facade simplifies **calling into** a subsystem. Observer **fans out** notifications after something happened. How do both appear in this greenhouse (Phase 7 overview vs this phase)?

> [!NOTE]
> **Your answer**
>
> Facade simplifies calling into a subsystem: you ask one object and it collects everything for you. Observer fans out notifications after something already happened. In our greenhouse the Phase 7 overview facade gathers zones, devices, readings and the recommendation into one response. This phase's event bus notifies the threshold checker, the alert writer and later the WebSocket when a new reading or a failed command happens.

9. Contrast Observer with **Command**. Command captures **intent to act**. Observer propagates **outcomes**. How can `execute()` publish an event without the command class knowing who persists alerts?

> [!NOTE]
> **Your answer**
>
> Command is about the intent to do something (start the pump), Observer spreads what happened after (the command failed). The command doesn't need to know who saves alerts: after it runs, the service just publishes a CommandFailed event on the bus it was given. Whoever subscribed (the alert subscriber, later the WebSocket) reacts. The command class never imports the alerts repository.

10. One subscriber throws during `notify` / `publish` and aborts the loop, so later subscribers never run. Why is that a trap? What should the bus do so a failing alert writer does not block metrics (or later WebSocket) subscribers?

> [!NOTE]
> **Your answer**
>
> It's a trap because one broken subscriber would silently stop all the others, for example a failing alert writer would block metrics or the WebSocket, and the publisher's job could look failed too. Our EventBus catches the exception for each handler, logs it, and keeps calling the next handlers. The reading or command that triggered the event is already saved, so it isn't undone.
