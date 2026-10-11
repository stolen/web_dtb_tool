## MODIFIED Requirements

### Requirement: Legacy output compatibility
For the legacy option vocabulary, the generated overlay SHALL be byte-identical
to the output of the reference generator the service was derived from for every
input and option set whose reference output is already canonically encoded, and
SHALL otherwise be the canonical encoding of the same overlay. Canonical encoding
derives fragments and the `__symbols__`, `__fixups__`, and `__local_fixups__`
metadata from the constructed overlay model, and may therefore include metadata
the reference generator omitted, such as `__symbols__` for an internally
referenced label.

#### Scenario: Byte-identical output
- **WHEN** the generator is run on a reference DTB and legacy option set whose pinned reference output is canonically encoded
- **THEN** its bytes equal the pinned reference output for that same input and option set

#### Scenario: Canonical fallback
- **WHEN** the generator produces an overlay whose reference output is not canonically encoded
- **THEN** the result is the canonical encoding of the same overlay and is accepted as equivalent to the reference output

#### Scenario: Internal references carry symbol metadata
- **WHEN** the generator produces an overlay containing an internally referenced label
- **THEN** the result carries the canonical `__symbols__` and `__local_fixups__` metadata for that label
