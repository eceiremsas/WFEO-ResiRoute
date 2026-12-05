## Summary

<!-- What does this change and why? Link the issue. -->

## Type

- [ ] feat
- [ ] fix
- [ ] docs
- [ ] test / ci / build / chore

## Checklist

- [ ] `pytest` passes and new behaviour is covered by tests
- [ ] `ruff check src tests` passes
- [ ] Every new output carries a provenance label (measured / simulated / synthetic / estimate)
- [ ] No path lets a recommendation reach a channel without a named approval
- [ ] Missing or stale data still yields "likely closed", never "no known obstruction"
- [ ] Documentation and `CHANGELOG.md` updated
- [ ] If the engine changed: `resiroute static-demo` re-run so the live demo matches
