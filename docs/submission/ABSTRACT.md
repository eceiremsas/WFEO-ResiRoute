# Abstract (draft for the Zealous form, G6)

Draft taken from JURY_BRIEF.md; use it only if the form asks for an abstract, and shorten it to
the form's limit. Every number is in the cited documents.

---

Floods close roads by vehicle, and today's maps do not show it. When Istanbul flooded on
14 October 2026, underpasses filled, cars were swept away and six people died. A dispatcher's question, "which roads can my ambulance still use?", has no answer on today's
maps, because roads close by vehicle: 20 cm stops a panel-van ambulance (Ford Transit manual); a large SUV stays stable
in 50 cm. ResiRoute is open-source decision support for disaster coordination centres. From open forecasts and OpenStreetMap it estimates, for eight vehicle classes, the chance
that each road is impassable, never "safe". It counts the people an ambulance
can no longer reach in 8 minutes and proposes ambulance moves and closures, ideally the day
before. Each output waits for its competent authority and uses existing channels (SMS, Waze, CAP).
On synthetic data two moves raise coverage from 33 % to 50 %. These layers work on top of any
flood ranking: on the real night our preregistered ranking was no better than a simple engineer's
rule (1 vs 2 of six flood points), so ResiRoute can start with the rule today and improve with the
city's underpass inventory.
