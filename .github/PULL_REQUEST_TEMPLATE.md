## Summary

Describe the problem and the change. Keep the scope explicit.

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Refactor with no intended behavior change
- [ ] Documentation
- [ ] CI / repository maintenance

## Manufacturing impact

- [ ] No generated geometry or layer mapping changes
- [ ] Mechanical geometry changes
- [ ] Silkscreen / typography changes
- [ ] Copper / mask / ENIG changes
- [ ] Overlay / DXF / metal output changes

Explain any checked manufacturing-impact item:

## Validation

- [ ] `ruff check --select E9,F63,F7,F82 .`
- [ ] `python scripts/check_repo.py`
- [ ] `pytest --cov=eurorack_panelgen --cov-branch`
- [ ] Relevant generated outputs inspected
- [ ] KiCad DRC/export run when PCB output changed

## Compatibility

Describe schema, CLI, generated-file, or host-integration compatibility impact. State `None` if there is none.

## Documentation

- [ ] User-visible behavior is documented in `docs/`
- [ ] No documentation change is required

## Checklist

- [ ] The change stays within the Eurorack-specific project scope.
- [ ] Tests fail without the fix/feature where a regression test is appropriate.
- [ ] No generated build tree or font binary is committed unintentionally.
- [ ] No secret, token, private path, or proprietary fixture is included.
