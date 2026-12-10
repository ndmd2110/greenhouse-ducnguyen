# Phase 3 — Abstract Factory questions

**Pattern / focus:** Abstract Factory.

## A. Pattern

1. State the intent of Abstract Factory in plain language. What goes wrong when related products are chosen independently (`if format` for each piece) instead of as a **family**?

> [!NOTE]
> **Your answer**
>
> Abstract Factory lets u create a set of objects that have similar features like a chair has 4 legs and it has many styles of chair .If u mix it up independently you might have some bugs relating to compatibility.

2. Name the main participants (**abstract factory**, **concrete factory**, **abstract products**, **concrete products**, **client**). How does choosing a factory at the start **commit** the client to one family?

> [!NOTE]
> **Your answer**
>
> Abstract Factory: The general blueprint for making a set of product  
> Concrete Factory: the actual implementations  
> Abstract Products: the general features of the item being created  
> Concrete Products: A specific item (more detailed one)  
> Commitment: When you pick a factory at the beginning, you're locked into that specific family, so you can't accidentally mix up mismatched items.

3. When should you use Abstract Factory, and when should you skip it (for example only one product type per request, or mixing siblings is valid)?

> [!NOTE]
> **Your answer**
>
> Use it: When you need to build matching kits or product lines.
>
> Skip it: If you're just making one standalone item or if mixing different types together doesn't matter.

## B. This phase of the application

4. In this lab, what is a **device family**, and what does `create_device_set()` (or your equivalent) return? Why must a simulation kit and an edge kit not mix incompatible siblings?

> [!NOTE]
> **Your answer**
>
> Definition: A group of devices built for a specific setup (simulation vs. edge). create_device_set() returns a full kit of sensors and actuators.
>
> Why no mixing: Simulation uses fake mock data while edge has hardware specs; mixing them causes config errors.

5. Phase 2 Factory Method creators still exist. How does Abstract Factory **compose** them rather than replace them? What would you lose if you deleted the sensor creators and inlined all construction inside the family factory?

> [!NOTE]
> **Your answer**
>
> Composition: The abstract factory calls the Phase 2 sensor creators under the hood instead of rewriting them from scratch.
>
> What you lose: You'd lose code reusability and end up duplicating code, breaking the DRY rule.

6. Why add a `device_family` column on the existing `devices` table (with a default/backfill such as `"simulation"`) instead of a new table per family? What happens to Phase 2 sensor rows if you forget the backfill?

> [!NOTE]
> **Your answer**
>
> Why one table: Sensors and actuators are still devices and share the same attributes, so a column is way cleaner than separate tables.
>
> Missing backfill: Old rows would have a null family value and crash database queries since it's set to nullable=False.

7. `POST /api/devices/provision` returns a kit (expected size: two sensors and two actuators). `GET /api/devices` can filter by `family` and `role`. Why must the UI be able to filter by family? Why do `/api/sensors` routes from Phase 2 still need to work?

> [!NOTE]
> **Your answer**
>
> UI filtering: So users can easily toggle between simulation and edge devices on the dashboard.
>
> Phase 2 routes: For backward compatibility so old single-sensor endpoints and tests don't break.

## C. Compare, contrast, and scenarios

8. Draw the contrast in one paragraph: Factory Method vs Abstract Factory. Use the questions “which **one** product?” versus “which product **line**?” and mention that Abstract Factory often **uses** Factory Method–style methods inside.

> [!NOTE]
> **Your answer**
>
> Contrast: Factory Method asks "which one product?" to make a single item (like just a sensor), while Abstract Factory asks "which product kit?" to create a whole family of matching items together. Abstract factories usually use factory methods inside them to build the individual pieces.

9. A DTO or HTTP handler constructs concrete simulation/edge device types directly, bypassing the family factory. What consistency bug can that reintroduce? How should HTTP stay on the abstract factory / service instead?

> [!NOTE]
> **Your answer**
>
> Consistency bug: You could accidentally hardcode mismatched configs or wrong types together.
>
> Fix: HTTP should only call the application service/factory, keeping creation rules safe and hidden away from the API layer.

10. Someone proposes a single “god factory” that creates locations, readings, and devices “because we already have a factory.” Why is that a misuse of Abstract Factory?

> [!NOTE]
> **Your answer**
>
> Abstract Factory is meant for creating matching product families/kits, not throwing completely unrelated things like locations, readings, and devices into one massive, messy class.
