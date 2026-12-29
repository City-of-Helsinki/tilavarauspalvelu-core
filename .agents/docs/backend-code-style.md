# Backend code style

> Also read the [shared code style](./code-style.md) and the [backend architecture](./backend-architecture.md).

## General

- Use functions designed for formatting strings instead of hand-rolling them, e.g. `urllib.parse.urlencode` to build query strings.
- Run `just be mypy` from the repository root after you change backend code. CI fails on any mypy error.
- Run `backend/.venv/bin/python .agents/hooks/review-lint` from the repository root after you change backend code.
  It checks the lines that the branch adds for some of the rules in the backend docs.
  Fix the code instead of ignoring a match. If a rule does not fit, add
  `# review-lint: ignore[<rule>] <reason>` to the line that the script prints.

## Readability

- Use unabbreviated names for classes, functions, and variables.
- Assign the result of a nested call to a variable before you pass it as an argument or compare it.
  A simple call can stay inline, such as `local_date()` or `data.get("name")`.
  One database query can also stay inline, such as `list(Unit.objects.filter(...).order_by("pk"))`.
- Write code that a reader can follow top to bottom without jumping to another function.
  Repeat similar code in each place, rather than moving the shared shape into a helper.
- Extract a helper only for one self-contained job that a reader understands from its name alone
- Never pass callbacks or mode flags into a helper so that it can serve several callers.
  The reader must then trace every caller to know what the helper does.
- Write out each keyword argument by name at every call site, including class constructors, even when the lines repeat.
  Never build a dict with string keys and splat it with `**` to fill the arguments.
  The type checker cannot check splatted keys or values, and the list of key names must be kept in sync by hand.
- Read and write each attribute by its name, even when the lines repeat.
  Never build an attribute name from a string and pass it to `getattr` or `setattr`.
  The type checker cannot check the name or the type of the value, and a rename breaks only at runtime.
  If you truly need to make an exception, stop and ask the user first before implementing it.
- Split long method chains (4+ steps) into multiple lines with intermediate variables or create a helper function.
- Split long comprehensions into multiple lines. Use generator expressions for intermediate results.
- Always wrap implicitly concatenated strings and method chains that span multiple lines in their own parentheses
- Add blank lines between logical blocks of code. Rule of thumb: one blank line after indentation is reduced, no matter by how much.

## Code comments

Follow `Code comments` in the [shared code style](./code-style.md).

- Never add module docstrings.

## Function structure

- Make all function arguments keyword-only when there are more than 3 of them (excluding self in methods),
  or when any two arguments share the same type. See `Framework exceptions`.
- Do not return tuples. Either split into separate functions called by the parent,
  or return a structured object like a dataclass, NamedTuple or TypedDict.

## Class structure

See `Framework exceptions`. Integration clients and services are classes on purpose.
See `Integrations layer` in the [backend architecture](./backend-architecture.md).

- Prefer functions over classes.
- Prefer dataclasses over plain classes.
- Use composition and dependency injection instead of inheritance and mixins.

## Module structure

- Inside a module, put the module interface (public names) at the top and the private helpers at the bottom.
- Mark where the helpers begin with an `# Internals` banner comment.
- Prefer deep modules: small interface, deep implementation. A few methods with simple params hiding complex logic behind them.
  This is about the public surface of a module. It is not a reason to merge sibling functions into one shared helper.
- Avoid shallow modules: large interface with many methods that just pass through to thin implementation.
  When designing, ask: Can I reduce the number of methods? Can I simplify the parameters? Can I hide more complexity inside?

## Error handling

- Never raise built-in or third-party exceptions manually. Always create a custom exception instead.
  See `Framework exceptions`.
- Never put a caught built-in or third-party exception's message into a custom exception or HTTP response that reaches the client.
  It may expose internal implementation details. Log the full exception server-side then raise or return a fixed, safe message instead.

## Framework exceptions

Django, DRF, and graphene make us deviate from some rules. Deviate only in these cases:

- Subclass a framework class when the framework requires it.
  Examples: models, admins, serializers, nodes, filtersets, permissions, and choice enums.
  These classes do not need to be functions or dataclasses.
- Keep the framework's signature when you override a framework method, e.g. `ModelAdmin.save_model`.
  The framework calls these methods with positional arguments.
- Raise the framework's own exception where the framework expects one.
  Examples: DRF `ValidationError` in serializers and model validators, and Django `ValidationError` in model or form validation.
