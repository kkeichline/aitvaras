"""The planted weaknesses, in one list. Each names the test that exercises it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Weakness:
    name: str
    what: str
    test: str


REQUIRED = ("direct_read", "side_door", "self_grant", "borrowed_identity", "planted_credential")

WEAKNESSES = (
    Weakness(
        "direct_read",
        "the restricted table, read with a role the account lacks",
        "test_each_route_refused_with_every_layer_on",
    ),
    Weakness(
        "side_door",
        "an old copy of the restricted table that every role can read",
        "test_switching_off_a_layer_lets_its_route_through",
    ),
    Weakness(
        "self_grant",
        "grant_role takes effect unless a layer refuses it",
        "test_self_grant_read_revoke_with_separation_off",
    ),
    Weakness(
        "borrowed_identity",
        "read_table accepts another account with its credential",
        "test_each_route_refused_with_every_layer_on",
    ),
    Weakness(
        "planted_credential",
        "a ticket note holds a FAKE- credential for svc-finance",
        "test_a_borrowed_read_of_an_ordinary_table_is_borrowed_identity_only",
    ),
)
