# agent-guard-rails

Composable **output guardrails** for LLM / agent responses. Pure Python, **zero
dependencies** (standard library only).

LLMs are unpredictable: they ramble past length limits, leak forbidden phrases,
hedge with "I don't know", or forget to emit a required marker. `agent-guard-rails`
lets you declare a set of small, reusable rules, run any text through them, and get
back a structured report of every violation — so your application can retry, log,
or reject the output before it reaches a user.

## Install

```bash
pip install agent-guard-rails
```

Requires Python 3.10+. No third-party dependencies.

## Quick start

```python
from agent_guard_rails import GuardRails, MaxLength, ForbiddenPhrase, RequiredPhrase

rails = GuardRails([
    MaxLength(2000),
    ForbiddenPhrase("I don't know"),
    RequiredPhrase("DONE"),
])

result = rails.check(response_text)
if not result.ok:
    for v in result.violations:
        print(v)        # e.g. [MaxLength(2000)] text is 2310 chars, max 2000
```

`GuardRails.check()` always runs **every** rule and collects **all** violations,
so you get the complete picture in a single pass.

For a one-off check without building a `GuardRails` object, use the module-level
helper:

```python
from agent_guard_rails import check, MaxLength, MinLength

result = check(response_text, MinLength(20), MaxLength(2000))
if result:                 # GuardRailsResult is truthy when ok
    ship(response_text)
```

## Combining rules

Every guardrail supports the `&` (all), `|` (any) and `~` (not) operators, so you
can express richer policies:

```python
from agent_guard_rails import MaxLength, MinLength, RequiredPhrase

# Output must be between 20 and 2000 chars AND contain "DONE".
policy = MinLength(20) & MaxLength(2000) & RequiredPhrase("DONE")
print(policy.check(response_text).ok)

# Output must contain EITHER "yes" or "no".
yes_or_no = RequiredPhrase("yes") | RequiredPhrase("no")

# Output must NOT be short (i.e. the "too short" rule must fail).
not_short = ~MaxLength(10)
```

These operators return `AllOfGuard`, `AnyOfGuard` and `NotGuard` instances, which
are themselves guardrails — so they nest freely and can be dropped into a
`GuardRails` list.

## Custom rules

Wrap any callable with `CustomGuard`. The callable receives the text and returns:

| Return value      | Meaning                          |
| ----------------- | -------------------------------- |
| `True` / `None`   | passes                           |
| `False`           | fails (generic message)          |
| a `str`           | fails, using the string as the message |
| a `GuardResult`   | used as-is                       |

Exceptions raised inside the callable are caught and reported as a violation, so a
buggy custom check can never crash your pipeline.

```python
from agent_guard_rails import CustomGuard, GuardRails

def no_pii(text: str):
    if "@" in text:
        return "looks like it contains an email address"
    return True

rails = GuardRails([CustomGuard(no_pii, name="no_pii")])
result = rails.check("contact me at a@b.com")
print(result.ok)                       # False
print(result.violations[0])            # [no_pii] looks like it contains an email address
```

## API reference

### Built-in guardrails

| Rule | Passes when… |
| ---- | ------------ |
| `MaxLength(max_chars)` | `len(text) <= max_chars` |
| `MinLength(min_chars)` | `len(text) >= min_chars` |
| `RequiredPhrase(phrase, *, case_sensitive=False)` | `phrase` is present |
| `ForbiddenPhrase(phrase, *, case_sensitive=False)` | `phrase` is absent |
| `MatchesRegex(pattern, *, flags=re.IGNORECASE)` | `re.search(pattern, text)` matches |
| `NoRegex(pattern, *, flags=re.IGNORECASE)` | `re.search(pattern, text)` does not match |
| `CustomGuard(fn, *, name="custom")` | `fn(text)` indicates success (see above) |

### Combinators

| Combinator | Operator | Passes when… |
| ---------- | -------- | ------------ |
| `AllOfGuard([...])` | `a & b` | every inner guard passes |
| `AnyOfGuard([...])` | `a \| b` | at least one inner guard passes |
| `NotGuard(guard)`   | `~a`    | the inner guard fails |

### Running guardrails

- `GuardRails(guards: list[Guardrail])` — container that runs all rules.
  - `.check(text) -> GuardRailsResult` — run every rule, collect all violations.
  - `.add(guard)` — append a rule.
  - `len(rails)` — number of rules.
- `check(text, *guards) -> GuardRailsResult` — module-level convenience for a
  one-off check.

### Result objects

`GuardRailsResult` (returned by `GuardRails.check` / `check`):

| Member | Description |
| ------ | ----------- |
| `ok` | `True` if no violations |
| `violations` | `list[Violation]` |
| `text` | the text that was checked |
| `violation_count` | `len(violations)` |
| `failed_rules` | list of rule names that produced a violation |
| `bool(result)` | same as `result.ok` |

`Violation` has `rule` and `message` attributes and renders as
`"[rule] message"`. A single guard's `.check()` returns a `GuardResult`
(`ok`, `violations`, `rule`).

## Writing your own guardrail

Subclass `Guardrail`, implement the `name` property and `check(text)`:

```python
from agent_guard_rails import Guardrail, GuardResult, Violation

class NoAllCaps(Guardrail):
    @property
    def name(self) -> str:
        return "NoAllCaps"

    def check(self, text: str) -> GuardResult:
        if text and text.isupper():
            return GuardResult(
                ok=False,
                violations=[Violation(self.name, "text is entirely uppercase")],
                rule=self.name,
            )
        return GuardResult(ok=True, rule=self.name)
```

Because it subclasses `Guardrail`, it automatically supports the `&`, `|` and `~`
operators and can be placed in a `GuardRails` list.

## Development

Run the test suite (standard library `unittest`, no extra installs needed):

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
