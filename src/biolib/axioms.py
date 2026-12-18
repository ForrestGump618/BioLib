"""BioAxioms: a typed hierarchy of definitions, laws, principles and assumptions.

Nothing in this module is emitted as a Lean ``axiom``. Physical laws and biological
principles are curated statements linked to machine-checked theorems under explicit scope;
mechanistic assumptions remain assumptions. Empirical observations live in the evidence
layer and are never promoted to global axioms by this module.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from .knowledge.store import KnowledgeStore


class AxiomLayer(str, Enum):
    DEFINITIONS = "definitions"
    PHYSICAL_LAWS = "physical_laws"
    BIOLOGICAL_PRINCIPLES = "biological_principles"
    EMPIRICAL_OBSERVATIONS = "empirical_observations"
    MECHANISTIC_ASSUMPTIONS = "mechanistic_assumptions"
    FORMAL_THEOREMS = "formal_theorems"
    BIOLOGICAL_PREDICTIONS = "biological_predictions"


AXIOM_LAYER_ORDER = tuple(layer.value for layer in AxiomLayer)


def _item(
    identifier: str,
    layer: AxiomLayer,
    name: str,
    statement: str,
    *,
    scope: dict[str, Any] | None = None,
    assumptions: list[str] | None = None,
    evidence: list[str] | None = None,
    uncertainty: str = "",
    status: str = "curated",
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": identifier,
        "layer": layer.value,
        "name": name,
        "statement": statement,
        "scope": scope or {},
        "assumptions": assumptions or [],
        "evidence": evidence or [],
        "uncertainty": uncertainty,
        "status": status,
        "origin": "seed",
        "visibility": "public",
        "details": {"is_lean_axiom": False, **(details or {})},
    }


def seed_axioms() -> list[dict[str, Any]]:
    """The curated starter ontology. Extensible, versioned by source code and DB rows."""

    return [
        _item(
            "AX-DEF-0001", AxiomLayer.DEFINITIONS, "Non-negative biological amount",
            "A model amount has a real value constrained to be non-negative.",
            details={"lean": ["BioLib.Foundations.Basic.Amount.val_nonneg"]},
        ),
        _item(
            "AX-DEF-0002", AxiomLayer.DEFINITIONS, "Scoped biological context",
            "A knowledge item carries species, tissue, cell type, cell state, disease, experimental model and time window; unstated fields remain open rather than assumed equal.",
            details={"schema": "biolib.evidence.Context"},
        ),
        _item(
            "AX-DEF-0003", AxiomLayer.DEFINITIONS, "Interventional direct and indirect effect",
            "Effects are differences between clamped interventions on a causal model; direct and indirect effects hold the mediator at the control value in the appropriate contrast.",
            details={"lean": ["BioLib.Causality.Basic.CausalModel.naturalDirectEffect", "BioLib.Causality.Basic.CausalModel.naturalIndirectEffect"]},
        ),
        _item(
            "AX-DEF-0004", AxiomLayer.DEFINITIONS, "Discrete-time affine feedback",
            "x(n+1) = a*x(n) + b with feedback gain a and drive b; steady state is b/(1-a) when a != 1.",
            details={"lean": ["BioLib.Dynamics.Basic.affineTraj", "BioLib.Dynamics.Basic.steadyState"]},
        ),
        _item(
            "AX-LAW-0001", AxiomLayer.PHYSICAL_LAWS, "Closed-network stoichiometric conservation",
            "If every reaction preserves a weighted molecular total, then the weighted total of the closed reaction network is unchanged by any reaction flux.",
            scope={"model": "closed stoichiometric reaction network", "time": "any finite reaction sequence"},
            assumptions=["all reactions in the model are included", "the weight vector satisfies S^T r = 0 for every reaction", "no unmodeled inflow or outflow"],
            evidence=["BioLib.Conservation.Basic.weighted_total_conserved", "BioLib.Conservation.Basic.closed_system_mass_conservation"],
        ),
        _item(
            "AX-LAW-0002", AxiomLayer.PHYSICAL_LAWS, "Compartment balance",
            "For an open compartment, amount(t+1) = amount(t) + inflow(t) - outflow(t), so equal inflow and outflow leave the amount constant.",
            scope={"model": "single balance compartment", "time": "discrete observation steps"},
            assumptions=["inflow and outflow are the only modelled changes", "both fluxes are non-negative"],
            evidence=["BioLib.Conservation.Basic.openBalance_const_of_balanced_flux"],
        ),
        _item(
            "AX-PRIN-0001", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Conditional negative-feedback contraction",
            "An affine loop with gain 0 <= a < 1 cannot increase the distance to its steady state at any step.",
            scope={"model": "scalar affine update", "tissue": "unconstrained", "species": "model-level"},
            assumptions=["a != 1", "0 <= a", "a < 1", "constant drive b"],
            evidence=["BioLib.Dynamics.contraction_to_steadyState"],
            uncertainty="The theorem constrains the encoded model; the gain range must be measured for a biological system.",
        ),
        _item(
            "AX-PRIN-0002", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Positive-feedback amplification",
            "An affine loop with gain a > 1 cannot decrease the distance to its steady state; the fixed point exists but repels.",
            scope={"model": "scalar affine update"},
            assumptions=["a != 1", "a > 1", "constant drive b"],
            evidence=["BioLib.Dynamics.amplification_away_from_steadyState"],
            uncertainty="Bounded biological variables can leave the affine regime; the theorem does not assert indefinite growth in vivo.",
        ),
        _item(
            "AX-PRIN-0003", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Resource competition caps total uptake",
            "For a fixed shared pool and positive total demand, proportional sharing cannot deliver more than the available total.",
            scope={"model": "proportional resource sharing"},
            assumptions=["total supply is positive", "demands are non-negative", "sharing is proportional to demand"],
            evidence=["BioLib.Metabolism.competition_caps_uptake"],
        ),
        _item(
            "AX-PRIN-0004", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Redundant pathway residual",
            "In an additive two-arm model, clamping one arm leaves the other arm's weighted contribution intact.",
            scope={"model": "two parallel additive pathways"},
            assumptions=["both mediators follow the driver", "outcome is a weighted sum of the mediators", "clamping does not modify the other arm"],
            evidence=["BioLib.Causality.Models.redundant_pathway_intervention"],
            uncertainty="The residual is a model prediction; an interaction or shared cofactor violates additivity.",
        ),
        _item(
            "AX-PRIN-0005", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Full mediation removes the direct path",
            "If a mediator fully carries an effect, the natural direct effect at the encoded intervention contrast is zero.",
            scope={"model": "additive mediation family"},
            assumptions=["direct path coefficient equals zero", "outcome responds additively to direct and mediated contributions"],
            evidence=["BioLib.Causality.Models.full_mediation_instance", "BioLib.Causality.Basic.CausalModel.full_mediation_direct_effect_zero"],
        ),
        _item(
            "AX-PRIN-0006", AxiomLayer.BIOLOGICAL_PRINCIPLES, "Single-node irrelevance is not compositional",
            "There exists a two-input gate model in which each single intervention is inert while the pair changes the output.",
            scope={"model": "AND-like threshold gate", "quantifier": "existential model witness"},
            assumptions=["the output switches only when both inputs are present"],
            evidence=["BioLib.Causality.Models.conditional_synthetic_dependency"],
            uncertainty="This witnesses a possible failure of composition, not the claim that a particular biological pair is interactive.",
        ),
        _item(
            "AX-ASSUME-0001", AxiomLayer.MECHANISTIC_ASSUMPTIONS, "Additive mediation family",
            "The driving variable and mediator contribute additively to the outcome with coefficients d and i.",
            scope={"model": "medFree(d, i)"},
            assumptions=["no interaction term between driver and mediator"],
            uncertainty="A modelling assumption; it must not be represented as an empirical fact or a global Lean axiom.",
        ),
        _item(
            "AX-ASSUME-0002", AxiomLayer.MECHANISTIC_ASSUMPTIONS, "Two additive parallel arms",
            "Two mediator arms contribute with constant weights w1 and w2 to a shared outcome.",
            scope={"model": "netFree(w1, w2)"},
            assumptions=["no cross-arm interaction", "weights are constant over the modelled contrast"],
            uncertainty="A modelling assumption; saturation and synergy require a different model.",
        ),
        _item(
            "AX-ASSUME-0003", AxiomLayer.MECHANISTIC_ASSUMPTIONS, "Explicit context bridge",
            "Cross-context composition is permitted only through a reviewed BridgeAssumption whose declared mismatch set exactly equals the claims' mismatch set.",
            scope={"model": "evidence store composition"},
            assumptions=["unreviewed bridges are never used", "open context fields are not mismatches"],
            uncertainty="A bridge is an auditable modelling permission, not a demonstrated biological equivalence.",
        ),
    ]


def seed_public_claims(store: KnowledgeStore, claims) -> int:
    """Record public curated claims as observations, not as axioms or theorem dependencies."""

    inserted = 0
    for claim in claims:
        record = _item(
            "AX-OBS-" + claim.claim_id,
            AxiomLayer.EMPIRICAL_OBSERVATIONS,
            f"{claim.subject} {claim.relation} {claim.object}",
            claim.measurement,
            scope={
                "species": claim.species, "tissue": claim.tissue, "cell_type": claim.cell_type,
                "cell_state": claim.cell_state, "disease": claim.disease,
                "experimental_model": claim.experimental_model, "time_window": claim.time_window,
            },
            assumptions=list(claim.assumptions),
            evidence=[claim.claim_id],
            uncertainty="; ".join(claim.limitations),
            status=claim.review_status.value,
            details={"claim_id": claim.claim_id, "doi": claim.doi, "pmid": claim.pmid,
                     "source_location": claim.source_location, "relation": claim.relation,
                     "effect_direction": claim.effect_direction.value, "is_lean_axiom": False},
        )
        record["origin"] = "public_evidence"
        inserted += int(store.upsert_knowledge_item(record))
    return inserted


def seed_axioms_into_store(store: KnowledgeStore, claims=()) -> int:
    inserted = 0
    for item in seed_axioms():
        inserted += int(store.upsert_knowledge_item(item))
    inserted += seed_public_claims(store, claims)
    return inserted


__all__ = ["AXIOM_LAYER_ORDER", "AxiomLayer", "seed_axioms", "seed_axioms_into_store", "seed_public_claims"]
