# BioLib Theorem Catalog

**Scope and evidentiary status.** This catalog describes 98 top-level Lean `theorem` declarations across ten modules of BioLib. Every proof is a conditional mathematical result about the library's explicit definitions and encoded hypotheses. The proofs come from the formal model and are **not empirical validation** of any organism, pathway, intervention, clinical effect, or other biological claim. Biological interpretations below are explanations of what a theorem says *inside that model*; the empirical question of whether a model's assumptions hold is separate.

**Count reconciliation.** The live source is authoritative: **84 column-leading `theorem` declarations + 14 top-level `@[simp] theorem` declarations = 98 theorem declarations**. The earlier v0.1.0 count of 79 was the unadorned subset; five Phase III templates now raise it to 84 from a line-start `theorem` scan. The 14 simp-attributed declarations are real theorems and are included here, not hidden or reclassified. Both subsets appear throughout the catalog and in the machine-readable [theorem catalog JSON](theorem_catalog.json).

## Module inventory

| Module | Source | All theorems | Column-leading `theorem` | `@[simp] theorem` |
|---|---|---:|---:|---:|
| `BioLib.Foundations.Basic` | [BioLib/Foundations/Basic.lean](../BioLib/Foundations/Basic.lean) | 4 | 2 | 2 |
| `BioLib.Foundations.Sum` | [BioLib/Foundations/Sum.lean](../BioLib/Foundations/Sum.lean) | 1 | 1 | 0 |
| `BioLib.Conservation.Basic` | [BioLib/Conservation/Basic.lean](../BioLib/Conservation/Basic.lean) | 6 | 6 | 0 |
| `BioLib.Metabolism.Basic` | [BioLib/Metabolism/Basic.lean](../BioLib/Metabolism/Basic.lean) | 7 | 7 | 0 |
| `BioLib.Transport.Basic` | [BioLib/Transport/Basic.lean](../BioLib/Transport/Basic.lean) | 3 | 3 | 0 |
| `BioLib.Dynamics.Basic` | [BioLib/Dynamics/Basic.lean](../BioLib/Dynamics/Basic.lean) | 11 | 11 | 0 |
| `BioLib.Causality.Basic` | [BioLib/Causality/Basic.lean](../BioLib/Causality/Basic.lean) | 15 | 13 | 2 |
| `BioLib.Causality.Models` | [BioLib/Causality/Models.lean](../BioLib/Causality/Models.lean) | 39 | 29 | 10 |
| `BioLib.Identifiability.Basic` | [BioLib/Identifiability/Basic.lean](../BioLib/Identifiability/Basic.lean) | 7 | 7 | 0 |
| `BioLib.PhaseIII.Basic` | [BioLib/PhaseIII/Basic.lean](../BioLib/PhaseIII/Basic.lean) | 5 | 5 | 0 |
| **Total** | **10 modules** | **98** | **84** | **14** |

## Coverage and conventions

- **Theorem metadata:** all **98/98** entries have a fully qualified Lean name, module, source file, declaration line, readable mathematical statement, biological interpretation, assumption list, concrete valid application example, explicit failure condition or counterexample, and tags.
- **Substantive coverage:** **47** entries carry the `substantive` tag. These cover the main conservation, allocation, transport, dynamics, causal/mediation, explicit model, and identifiability results with all seven requested aspects, exceeding the requested minimum of 24. Routine definition/congruence/model-construction results remain documented with the same schema and state honestly where they carry no standalone biological claim.
- **`biological_interpretation`** states what the formal result means for the model; it does not assert biological truth beyond the encoded definitions and assumptions.
- **`assumptions`** lists the Lean hypotheses, typeclass requirements, definitions, or model fields on which the theorem depends. Implicit hypotheses such as hard-intervention and composition laws are named for `CausalModel` results.
- **`example`** gives a concrete valid instance. For formal helper theorems, the example is a formal arithmetic or model-construction instance rather than an invented biological application.
- **`failure_condition`** gives an explicit boundary or counterexample where a stated hypothesis fails, or states that the result is formal and makes no standalone biological claim. For existential results it records what the witness does not assert.
- **Tags** are lowercase strings. `simp` marks the 14 source declarations carrying `@[simp]`; `substantive` marks the expanded coverage set. Module/category tags support filtering.

## Theorems by module

### `BioLib.Foundations.Basic`

Source: [BioLib/Foundations/Basic.lean](../BioLib/Foundations/Basic.lean) - **4 theorems** (2 column-leading, 2 `@[simp]`).

#### `BioLib.Amount.add_val`

- **Lean name:** `BioLib.Amount.add_val`
- **Module:** `BioLib.Foundations.Basic`
- **Lean source:** [BioLib/Foundations/Basic.lean:94](../BioLib/Foundations/Basic.lean#L94)
- **Mathematical statement:** (a + b).val = a.val + b.val for Amount values a and b.
- **Biological interpretation:** Componentwise addition for nonnegative amounts; a representation-level bookkeeping identity, not an empirical claim.
- **Assumptions:**
  - a and b are valid Amount values, so each already carries a proof that its value is nonnegative.
- **Valid application example:** For Amount values with values 2 and 3, the sum has value 5.
- **Failure condition / counterexample:** No standalone biological claim. A negative real value does not inhabit Amount, and subtraction is outside this additive operation.
- **Tags:** `foundations`, `amount`, `arithmetic`, `helper`, `simp`

#### `BioLib.Amount.zero_val`

- **Lean name:** `BioLib.Amount.zero_val`
- **Module:** `BioLib.Foundations.Basic`
- **Lean source:** [BioLib/Foundations/Basic.lean:96](../BioLib/Foundations/Basic.lean#L96)
- **Mathematical statement:** (0 : Amount).val = 0.
- **Biological interpretation:** The zero amount is represented by numerical zero; formal initialization bookkeeping only.
- **Assumptions:**
  - The library Zero instance for Amount is in scope.
- **Valid application example:** The value of the zero Amount is 0.
- **Failure condition / counterexample:** No standalone biological claim. This says nothing about whether an unmeasured biological quantity is empirically zero.
- **Tags:** `foundations`, `amount`, `arithmetic`, `helper`, `simp`

#### `BioLib.Amount.val_nonneg`

- **Lean name:** `BioLib.Amount.val_nonneg`
- **Module:** `BioLib.Foundations.Basic`
- **Lean source:** [BioLib/Foundations/Basic.lean:99](../BioLib/Foundations/Basic.lean#L99)
- **Mathematical statement:** For every a : Amount, 0 ≤ a.val.
- **Biological interpretation:** Nonnegativity is built into the Amount type; this is a modelling convention for modeled amounts, not evidence that every measured quantity is nonnegative.
- **Assumptions:**
  - a is a constructed Amount, which includes a proof of 0 ≤ a.val.
- **Valid application example:** An Amount constructed with val = 2.5 and a proof that 0 ≤ 2.5 satisfies 0 ≤ a.val.
- **Failure condition / counterexample:** No standalone biological claim. The real number -1 has no valid Amount construction, so a negative value belongs to a different type or an explicitly signed model.
- **Tags:** `foundations`, `amount`, `nonnegativity`, `typing`

#### `BioLib.effect_transfer`

- **Lean name:** `BioLib.effect_transfer`
- **Module:** `BioLib.Foundations.Basic`
- **Lean source:** [BioLib/Foundations/Basic.lean:179](../BioLib/Foundations/Basic.lean#L179)
- **Mathematical statement:** For a ContextBridge B : ContextBridge M₁ M₂, M₂.effect i (B.map e) t = M₁.effect i e t.
- **Biological interpretation:** An intervention effect transfers from one biological context to another only when an explicit bridge preserves responses for every intervention, time, and entity; the bridge is a hypothesis, not an empirical finding.
- **Assumptions:**
  - B.preserves holds: M₂.response i t (B.map e) = M₁.response i t e for all i, t, e.
  - effect is defined as treated response minus response under the common baselineIntervention.
- **Valid application example:** Take source responses 2 at baseline and 5 under treatment (effect 3), and target responses 7 at baseline and 10 under treatment, with B.map identifying the entity. The target effect is 10 - 7 = 3, equal to the source effect.
- **Failure condition / counterexample:** If the target has responses 2 at baseline and 4 under treatment, its effect is 2 rather than 3; the required response-preservation hypothesis fails. A bridge proved only for the treated condition need not preserve differences from baseline.
- **Tags:** `foundations`, `context-transfer`, `bridge`, `intervention-effect`, `substantive`

### `BioLib.Foundations.Sum`

Source: [BioLib/Foundations/Sum.lean](../BioLib/Foundations/Sum.lean) - **1 theorem** (1 column-leading, 0 `@[simp]`).

#### `BioLib.Foundations.sum_update_of_eq`

- **Lean name:** `BioLib.Foundations.sum_update_of_eq`
- **Module:** `BioLib.Foundations.Sum`
- **Lean source:** [BioLib/Foundations/Sum.lean:21](../BioLib/Foundations/Sum.lean#L21)
- **Mathematical statement:** For a finite type C, ∑ k, Function.update x c v k = (∑ k, x k) + (v - x c).
- **Biological interpretation:** A single-compartment replacement changes a finite system total by exactly the local difference; this is reusable finite-sum bookkeeping, not a biological mechanism.
- **Assumptions:**
  - C has Fintype and DecidableEq instances
  - x : C → ℝ and c : C, v : ℝ
- **Valid application example:** On two compartments with values 1 and 4, replacing the first value by 10 changes the total from 5 to 14, which equals 5 + (10 - 1).
- **Failure condition / counterexample:** No standalone biological claim. If two coordinates are changed, the one-coordinate formula does not apply directly; for example, replacing both 1 and 4 by 10 gives a total change of 15 rather than either single-coordinate difference.
- **Tags:** `foundations`, `finite-sum`, `bookkeeping`, `helper`

### `BioLib.Conservation.Basic`

Source: [BioLib/Conservation/Basic.lean](../BioLib/Conservation/Basic.lean) - **6 theorems** (6 column-leading, 0 `@[simp]`).

#### `BioLib.Conservation.StoichNetwork.total_change`

- **Lean name:** `BioLib.Conservation.StoichNetwork.total_change`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:37](../BioLib/Conservation/Basic.lean#L37)
- **Mathematical statement:** ∑ s, ∑ r, ν(r,s) v(r) = ∑ r, (∑ s, ν(r,s)) v(r).
- **Biological interpretation:** Aggregates a stoichiometric network's per-species flux contributions by reaction; it is an accounting rearrangement, conditional on the declared ν matrix.
- **Assumptions:**
  - S and R are finite types
  - N : StoichNetwork S R supplies real coefficients
  - v : R → ℝ is an arbitrary real flux assignment
- **Valid application example:** For species A,B and reaction A → B with ν(A) = -1, ν(B) = 1 at flux 2, the left sum is (-1·2) + (1·2) = 0 and the right sum is (-1 + 1)·2 = 0.
- **Failure condition / counterexample:** No standalone empirical claim. With ν(A) = -1, ν(B) = 2 at flux 1, the identity still holds and yields 1; interpreting this as a change of zero would miss the unbalanced stoichiometry.
- **Tags:** `conservation`, `stoichiometry`, `finite-sum`, `accounting`

#### `BioLib.Conservation.closed_system_mass_conservation`

- **Lean name:** `BioLib.Conservation.closed_system_mass_conservation`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:50](../BioLib/Conservation/Basic.lean#L50)
- **Mathematical statement:** If ∑ s, ν(r,s) = 0 for every reaction r, then ∑ s, ∑ r, ν(r,s) v(r) = 0 for every flux vector v.
- **Biological interpretation:** In a modeled network where every reaction column is balanced, reaction flux produces zero net change in the unweighted total; closure and mass balance are encoded assumptions, not claims about a real organism.
- **Assumptions:**
  - S and R are finite types
  - ∀ r, ∑ s, N.nu r s = 0
  - v : R → ℝ is arbitrary; no nonnegativity or kinetic assumption is used
- **Valid application example:** If A → B has ν(A) = -1 and ν(B) = 1, the column sums to zero, so at any flux v the total change is -v + v = 0.
- **Failure condition / counterexample:** If one reaction has ν(A) = -1 and ν(B) = 2, its column sums to 1; at flux 1 the claimed total change is 1, not 0. Omitting an exchange reaction from the modeled network also leaves the encoded closure assumption unjustified.
- **Tags:** `conservation`, `mass-balance`, `closed-system`, `stoichiometry`, `substantive`

#### `BioLib.Conservation.weighted_total_conserved`

- **Lean name:** `BioLib.Conservation.weighted_total_conserved`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:62](../BioLib/Conservation/Basic.lean#L62)
- **Mathematical statement:** If ∑ s, w(s) ν(r,s) = 0 for every reaction r, then ∑ s, w(s) (∑ r, ν(r,s) v(r)) = 0 for every flux vector v.
- **Biological interpretation:** A weighted moiety is conserved exactly when every modeled reaction preserves that weighted combination; the theorem derives invariance from that explicit stoichiometric condition.
- **Assumptions:**
  - S and R are finite types
  - w : S → ℝ
  - ∀ r, ∑ s, w(s) N.nu r s = 0
  - v : R → ℝ is arbitrary
- **Valid application example:** For a reaction X → Y with ν(X) = -1, ν(Y) = 1 and weights w(X) = w(Y) = 2, each reaction's weighted sum is -2 + 2 = 0, so the weighted total change is zero at every flux.
- **Failure condition / counterexample:** For the same reaction, choosing w(X) = 1 and w(Y) = 0 gives a reaction weight sum of -1; at flux 1 the weighted change is -1, not zero.
- **Tags:** `conservation`, `moiety`, `weighted-total`, `stoichiometry`, `substantive`

#### `BioLib.Conservation.openBalance_eq_initial_add_net`

- **Lean name:** `BioLib.Conservation.openBalance_eq_initial_add_net`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:91](../BioLib/Conservation/Basic.lean#L91)
- **Mathematical statement:** For every n, openBalance x0 inflow outflow n = x0 + ∑ k in range n, (inflow k - outflow k).
- **Biological interpretation:** The discrete-time balance of an open compartment is its initial amount plus accumulated net inflow; this is an accounting identity for the defined recurrence.
- **Assumptions:**
  - inflow and outflow are real sequences indexed by natural steps
  - openBalance is defined by x₀ = x0 and xₙ₊₁ = xₙ + inflow n - outflow n
  - The theorem uses real arithmetic and does not impose nonnegativity
- **Valid application example:** With x0 = 3, constant inflow 2, and constant outflow 1, after two steps the recurrence gives 5, equal to 3 + ((2 - 1) + (2 - 1)).
- **Failure condition / counterexample:** No independent empirical claim: hidden loss or an unmodeled reservoir breaks the modeled balance, not the theorem's arithmetic. For comparison, forgetting the outflow would compute 7 rather than the recurrence's 5 after two steps.
- **Tags:** `conservation`, `open-system`, `compartment-balance`, `discrete-time`, `substantive`

#### `BioLib.Conservation.openBalance_const_of_balanced_flux`

- **Lean name:** `BioLib.Conservation.openBalance_const_of_balanced_flux`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:104](../BioLib/Conservation/Basic.lean#L104)
- **Mathematical statement:** If inflow n = outflow n for every n, then openBalance x0 inflow outflow n = x0 for every n.
- **Biological interpretation:** An open compartment with equal modeled influx and efflux at every step remains at its initial amount; being open alone does not force change.
- **Assumptions:**
  - ∀ n, inflow n = outflow n
  - The same openBalance recurrence and real-valued sequences are used
- **Valid application example:** With x0 = 5 and inflow n = outflow n = 2 at every step, openBalance stays 5 at every step.
- **Failure condition / counterexample:** Take x0 = 5, inflow 0 = 0, and outflow 0 = 1. In the next step the amount is 4, not 5, because the stepwise balance condition fails.
- **Tags:** `conservation`, `open-system`, `steady-state`, `compartment-balance`, `substantive`

#### `BioLib.Conservation.openBalance_nonneg`

- **Lean name:** `BioLib.Conservation.openBalance_nonneg`
- **Module:** `BioLib.Conservation.Basic`
- **Lean source:** [BioLib/Conservation/Basic.lean:118](../BioLib/Conservation/Basic.lean#L118)
- **Mathematical statement:** If 0 ≤ x0 and outflow n ≤ inflow n for every n, then 0 ≤ openBalance x0 inflow outflow n for every n.
- **Biological interpretation:** Within the open-compartment recurrence, nonnegativity persists when every step's efflux is covered by that step's influx; the hypothesis is part of the model.
- **Assumptions:**
  - 0 ≤ x0
  - ∀ n, outflow n ≤ inflow n
  - openBalance uses the stated discrete-time recurrence
- **Valid application example:** Starting from x0 = 1 with inflow 1 and outflow 0.5 at each step, every state is at least 1 and hence nonnegative.
- **Failure condition / counterexample:** Take x0 = 1, inflow 0 = 0, and outflow 0 = 2. Then openBalance at step 1 is -1, so nonnegativity fails when the stepwise covering assumption fails.
- **Tags:** `conservation`, `open-system`, `nonnegativity`, `compartment-balance`, `substantive`

### `BioLib.Metabolism.Basic`

Source: [BioLib/Metabolism/Basic.lean](../BioLib/Metabolism/Basic.lean) - **7 theorems** (7 column-leading, 0 `@[simp]`).

#### `BioLib.Metabolism.proportional_sharing_is_exhaustive`

- **Lean name:** `BioLib.Metabolism.proportional_sharing_is_exhaustive`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:40](../BioLib/Metabolism/Basic.lean#L40)
- **Mathematical statement:** If total = ∑ c, demand(c) and total ≠ 0, then ∑ c, demand(c) · (pool / total) = pool.
- **Biological interpretation:** Under proportional allocation, the modeled shares exhaust exactly the finite declared pool; the result is a budget identity of the allocation rule, not evidence about a real metabolic pool.
- **Assumptions:**
  - C is a finite type
  - total = ∑ c, demand c
  - total ≠ 0
  - share pool total demand = demand · (pool / total)
- **Valid application example:** Let pool = 12 and demands on two competitors be 1 and 3. Then total = 4 and shares are 1·(12/4) = 3 and 3·(12/4) = 9, summing to 12.
- **Failure condition / counterexample:** With demands 1 and -1, total = 0 and the division hypothesis fails; in Lean's totalized real division the computed shares sum to 0, which differs from pool = 12. Without the identity total = sum of demands the exhaustion conclusion can also fail.
- **Tags:** `metabolism`, `competition`, `proportional-sharing`, `budget`, `substantive`

#### `BioLib.Metabolism.competition_caps_uptake`

- **Lean name:** `BioLib.Metabolism.competition_caps_uptake`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:53](../BioLib/Metabolism/Basic.lean#L53)
- **Mathematical statement:** If 0 < total, pool ≤ total, and 0 ≤ demand, then demand · (pool / total) ≤ demand.
- **Biological interpretation:** In an oversubscribed proportional-allocation budget, each nonnegative demand receives at most what it requests; surplus allocation is not produced by this rule.
- **Assumptions:**
  - 0 < total
  - pool ≤ total
  - 0 ≤ demand
- **Valid application example:** For pool = 6, total = 12, and demand = 4, the allocated share is 4·(6/12) = 2 ≤ 4.
- **Failure condition / counterexample:** With pool = 15, total = 10, and demand = 10, the premise pool ≤ total fails and the share is 15 > 10. With demand = -1 and pool = 5, total = 10, the nonnegativity premise fails and the share is -0.5 > -1.
- **Tags:** `metabolism`, `competition`, `uptake-cap`, `proportional-sharing`, `substantive`

#### `BioLib.Metabolism.total_flux_le_total_capacity`

- **Lean name:** `BioLib.Metabolism.total_flux_le_total_capacity`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:78](../BioLib/Metabolism/Basic.lean#L78)
- **Mathematical statement:** For every FluxModel M, ∑ r, M.flux r ≤ ∑ r, M.capacity r.
- **Biological interpretation:** If a declared network flux assignment obeys each reaction's capacity bound, its summed flux is bounded by summed capacity; feasibility is an explicit field of FluxModel.
- **Assumptions:**
  - R is a finite type with DecidableEq
  - M.feasible : ∀ r, M.flux r ≤ M.capacity r
- **Valid application example:** Capacities (2, 3) and feasible fluxes (1, 2) give 1 + 2 = 3 ≤ 5 = 2 + 3.
- **Failure condition / counterexample:** Assigning flux 4 to a reaction of capacity 3 violates M.feasible and therefore is not an instance of the structure. The theorem does not derive capacity bounds from kinetics or data.
- **Tags:** `metabolism`, `flux-capacity`, `network-bound`, `substantive`

#### `BioLib.Metabolism.demand_above_capacity_unreachable`

- **Lean name:** `BioLib.Metabolism.demand_above_capacity_unreachable`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:87](../BioLib/Metabolism/Basic.lean#L87)
- **Mathematical statement:** If ∑ r, M.capacity r < demand, then every feasible M satisfies ∑ r, M.flux r < demand.
- **Biological interpretation:** A demand strictly above the summed modeled capacity is unattainable by any feasible flux in that network model.
- **Assumptions:**
  - M : FluxModel R
  - R is finite with DecidableEq
  - ∑ r, M.capacity r < demand
- **Valid application example:** Capacities (2, 3) sum to 5; for demand = 6 every feasible flux has sum at most 5 < 6.
- **Failure condition / counterexample:** With capacities (2, 3) and demand = 4, the strict gap premise fails and fluxes (2, 2) reach 4. Capacity or flux can in principle be negative in the structure; the strict inequality alone drives the conclusion.
- **Tags:** `metabolism`, `flux-capacity`, `unreachable-demand`, `substantive`

#### `BioLib.Metabolism.capacity_block_reduces_total`

- **Lean name:** `BioLib.Metabolism.capacity_block_reduces_total`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:105](../BioLib/Metabolism/Basic.lean#L105)
- **Mathematical statement:** For any cap : R → ℝ and r : R, ∑ k, Function.update cap r 0 k = (∑ k, cap k) - cap r.
- **Biological interpretation:** Setting one reaction's capacity to zero changes total declared capacity by subtracting that reaction's previous value; this is accounting, not a kinetic prediction.
- **Assumptions:**
  - R is finite with DecidableEq
  - cap : R → ℝ and r : R
- **Valid application example:** With capacities 2 and 3, blocking the first yields 3 = (2 + 3) - 2.
- **Failure condition / counterexample:** If cap r = -2 in capacities (-2, 3), zeroing r changes the total from 1 to 3, so it raises rather than lowers capacity despite the subtraction identity. If cap r = 0, the value is unchanged.
- **Tags:** `metabolism`, `flux-capacity`, `blocking`, `finite-sum`, `helper`

#### `BioLib.Metabolism.blocking_reduces_total_flux`

- **Lean name:** `BioLib.Metabolism.blocking_reduces_total_flux`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:116](../BioLib/Metabolism/Basic.lean#L116)
- **Mathematical statement:** If 0 < M.flux r, then ∑ k, (M.blocked r).flux k < ∑ k, M.flux k.
- **Biological interpretation:** In this accounting, zeroing a reaction that carries positive flux strictly lowers summed flux; other reactions are carried unchanged by M.blocked, so the statement does not model upregulation or rerouting.
- **Assumptions:**
  - M : FluxModel R
  - r : R
  - 0 < M.flux r
  - M.blocked r sets both flux and capacity at r to zero and leaves other coordinates unchanged
- **Valid application example:** With fluxes (2, 1), blocking the first leaves total flux 1, which is strictly less than 3.
- **Failure condition / counterexample:** If M.flux r = 0, blocking leaves the total equal rather than strictly lower. If M.flux r = -1, blocking increases the total because the zeroed entry replaces a negative value; positive flux is essential for the strict decrease.
- **Tags:** `metabolism`, `flux-capacity`, `blocking`, `compensation-limit`, `substantive`

#### `BioLib.Metabolism.blocked_demand_unreachable`

- **Lean name:** `BioLib.Metabolism.blocked_demand_unreachable`
- **Module:** `BioLib.Metabolism.Basic`
- **Lean source:** [BioLib/Metabolism/Basic.lean:129](../BioLib/Metabolism/Basic.lean#L129)
- **Mathematical statement:** If ∑ k, (M.blocked r).capacity k < demand, then ∑ k, (M.blocked r).flux k < demand.
- **Biological interpretation:** After a reaction is blocked, any demand above the remaining declared capacity is unattainable by feasible flux in the blocked model; compensation is bounded by remaining capacity.
- **Assumptions:**
  - M : FluxModel R
  - r : R
  - ∑ k, (M.blocked r).capacity k < demand
  - M.blocked r preserves feasibility by zeroing r
- **Valid application example:** With capacities (2, 3), blocking the first leaves capacity 3. A demand of 4 is then unattainable since every blocked feasible flux sums to at most 3 < 4.
- **Failure condition / counterexample:** With the same capacities and demand = 3, the remaining-capacity gap is absent and a feasible blocked flux totaling 3 can meet the demand. The conclusion also does not say surviving reactions actually reroute; it only bounds the blocked model.
- **Tags:** `metabolism`, `flux-capacity`, `blocking`, `compensation-limit`, `substantive`

### `BioLib.Transport.Basic`

Source: [BioLib/Transport/Basic.lean](../BioLib/Transport/Basic.lean) - **3 theorems** (3 column-leading, 0 `@[simp]`).

#### `BioLib.Transport.transfer_conserves_total`

- **Lean name:** `BioLib.Transport.transfer_conserves_total`
- **Module:** `BioLib.Transport.Basic`
- **Lean source:** [BioLib/Transport/Basic.lean:36](../BioLib/Transport/Basic.lean#L36)
- **Mathematical statement:** If c₁ ≠ c₂, then ∑ k, transfer x c₁ c₂ δ k = ∑ k, x k.
- **Biological interpretation:** Moving real-valued material from one distinct compartment to another is bookkeeping that leaves the system total unchanged; no nonnegativity or physical transportation mechanism is asserted.
- **Assumptions:**
  - C is finite with DecidableEq
  - c₁ ≠ c₂
  - δ : ℝ is an arbitrary real transfer amount
- **Valid application example:** From compartment values (5, 2, 1), transferring δ = 3 from the first to the second gives (2, 5, 1); both totals are 8.
- **Failure condition / counterexample:** If c₁ = c₂ = first compartment, transfer with δ = 3 maps (5, 2, 1) to (8, 2, 1), increasing the total from 8 to 11. Also, δ = 2 from a donor with amount 1 yields a negative donor, so conservation alone does not enforce nonnegativity.
- **Tags:** `transport`, `transfer`, `mass-conservation`, `compartments`, `substantive`

#### `BioLib.Transport.foldl_transfer_conserve`

- **Lean name:** `BioLib.Transport.foldl_transfer_conserve`
- **Module:** `BioLib.Transport.Basic`
- **Lean source:** [BioLib/Transport/Basic.lean:51](../BioLib/Transport/Basic.lean#L51)
- **Mathematical statement:** If every triple (source, target, amount) in a finite list has source ≠ target, folding transfer over the list preserves the sum of the compartment vector.
- **Biological interpretation:** Any finite sequence of modeled transfers between distinct compartments preserves the system total, regardless of order or transfer amounts.
- **Assumptions:**
  - C is finite with DecidableEq
  - ts : List (C × C × ℝ)
  - ∀ p ∈ ts, p.1 ≠ p.2.1
- **Valid application example:** Start from (5, 2, 1). Transfer 2 from A to B to get (3, 4, 1), then transfer 1 from B to C to get (3, 3, 2); every total is 8.
- **Failure condition / counterexample:** A list containing a self-transfer A → A by δ = 1 raises the total by 1 and violates the distinctness side condition. Large transfers can also make donors negative while preserving the algebraic sum.
- **Tags:** `transport`, `transfer`, `mass-conservation`, `multi-step`, `substantive`

#### `BioLib.Transport.effect_sign_transfer`

- **Lean name:** `BioLib.Transport.effect_sign_transfer`
- **Module:** `BioLib.Transport.Basic`
- **Lean source:** [BioLib/Transport/Basic.lean:70](../BioLib/Transport/Basic.lean#L70)
- **Mathematical statement:** If B : ContextBridge M₁ M₂ and 0 < M₁.effect i e t, then 0 < M₂.effect i (B.map e) t.
- **Biological interpretation:** A positive modeled effect transfers to the bridged context in the same direction only under an explicit response-preserving context bridge.
- **Assumptions:**
  - B : ContextBridge M₁ M₂, including preservation for every intervention, time, and entity
  - 0 < M₁.effect i e t
- **Valid application example:** If the source effect is 5 and a bridge preserves the response, the target effect for B.map e is also 5, hence positive.
- **Failure condition / counterexample:** If the target effect for the mapped entity is 0 or -2, the positive sign fails and B.preserves cannot hold for that source effect. A bridge that preserves only absolute treated responses, not baseline-relative effects, need not preserve the sign.
- **Tags:** `transport`, `context-transfer`, `effect-sign`, `bridge`, `substantive`

### `BioLib.Dynamics.Basic`

Source: [BioLib/Dynamics/Basic.lean](../BioLib/Dynamics/Basic.lean) - **11 theorems** (11 column-leading, 0 `@[simp]`).

#### `BioLib.Dynamics.steadyState_fixed`

- **Lean name:** `BioLib.Dynamics.steadyState_fixed`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:44](../BioLib/Dynamics/Basic.lean#L44)
- **Mathematical statement:** If a ≠ 1, then a · (b / (1 - a)) + b = b / (1 - a).
- **Biological interpretation:** For the scalar affine recursion xₙ₊₁ = a xₙ + b, the candidate b/(1-a) is an algebraic fixed point whenever the gain is not one.
- **Assumptions:**
  - a, b : ℝ
  - a ≠ 1
- **Valid application example:** For a = 0.5 and b = 2, steadyState = 2/0.5 = 4, and 0.5·4 + 2 = 4.
- **Failure condition / counterexample:** At a = 1 the denominator is zero and the candidate formula degenerates. With a = 1 and b = 2, the update is x ↦ x + 2, which has no fixed point since 1·x + 2 = x is impossible.
- **Tags:** `dynamics`, `affine`, `steady-state`, `fixed-point`, `substantive`

#### `BioLib.Dynamics.steadyState_exists`

- **Lean name:** `BioLib.Dynamics.steadyState_exists`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:56](../BioLib/Dynamics/Basic.lean#L56)
- **Mathematical statement:** If a ≠ 1, then there exists x : ℝ with a x + b = x.
- **Biological interpretation:** A scalar affine feedback model with gain different from one has an equilibrium in the real numbers; this is a property of the encoded recursion only.
- **Assumptions:**
  - a, b : ℝ
  - a ≠ 1
- **Valid application example:** For a = 0.5, b = 2, the witness x = 4 satisfies 0.5·4 + 2 = 4.
- **Failure condition / counterexample:** At a = 1, b = 2, no real fixed point exists. The boundary a = 1, b = 0 is excluded by the hypothesis although every real x is then fixed, so a ≠ 1 is sufficient for the witness construction rather than necessary in that degenerate case.
- **Tags:** `dynamics`, `affine`, `steady-state`, `existence`, `substantive`

#### `BioLib.Dynamics.steadyState_unique`

- **Lean name:** `BioLib.Dynamics.steadyState_unique`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:63](../BioLib/Dynamics/Basic.lean#L63)
- **Mathematical statement:** If a ≠ 1, a x + b = x, and a y + b = y, then x = y.
- **Biological interpretation:** For gain different from one, the affine model has at most one real equilibrium.
- **Assumptions:**
  - a, b, x, y : ℝ
  - a ≠ 1
  - a x + b = x
  - a y + b = y
- **Valid application example:** With a = 0.5, b = 2, any solution of 0.5z + 2 = z must equal 4.
- **Failure condition / counterexample:** At a = 1 and b = 0, every real number is fixed; for example x = 0 and y = 1 are distinct fixed points, so the gain hypothesis is needed for uniqueness.
- **Tags:** `dynamics`, `affine`, `steady-state`, `uniqueness`, `substantive`

#### `BioLib.Dynamics.affineTraj_eq`

- **Lean name:** `BioLib.Dynamics.affineTraj_eq`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:75](../BioLib/Dynamics/Basic.lean#L75)
- **Mathematical statement:** If a ≠ 1, affineTraj a b x0 n = a^n · (x0 - b/(1-a)) + b/(1-a) for every n.
- **Biological interpretation:** The exact time-n state is equilibrium plus the initial deviation multiplied by gain^n; all stability and threshold claims in this module follow from this formula.
- **Assumptions:**
  - a, b, x0 : ℝ
  - a ≠ 1
  - n : ℕ
  - affineTraj is defined by x₀ = x0 and xₙ₊₁ = a xₙ + b
- **Valid application example:** For a = 0.5, b = 2, x0 = 2, the equilibrium is 4 and n = 2 gives 0.5²·(2 - 4) + 4 = 3.5, matching the recurrence 2 → 3 → 3.5.
- **Failure condition / counterexample:** At a = 1 the formula divides by zero. With a = 1, b = 1, x0 = 0, n = 1, the recurrence gives 1 while the formula's totalized-division candidate gives 0; the hypothesis a ≠ 1 is essential.
- **Tags:** `dynamics`, `affine`, `trajectory`, `closed-form`, `substantive`

#### `BioLib.Dynamics.fixedPoint_persists`

- **Lean name:** `BioLib.Dynamics.fixedPoint_persists`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:94](../BioLib/Dynamics/Basic.lean#L94)
- **Mathematical statement:** If a c + b = c, then affineTraj a b c n = c for every n.
- **Biological interpretation:** A modelled state started exactly at an affine fixed point stays there for all discrete times; this holds without assuming a ≠ 1.
- **Assumptions:**
  - a, b, c : ℝ
  - a c + b = c
- **Valid application example:** With a = 0.5, b = 2, c = 4, the trajectory started at 4 remains 4 forever.
- **Failure condition / counterexample:** Starting at a non-fixed value breaks persistence. For a = 0.5, b = 2, c = 0, the state after one step is 2, not 0.
- **Tags:** `dynamics`, `affine`, `fixed-point`, `persistence`, `substantive`

#### `BioLib.Dynamics.constant_trajectory_is_fixedPoint`

- **Lean name:** `BioLib.Dynamics.constant_trajectory_is_fixedPoint`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:103](../BioLib/Dynamics/Basic.lean#L103)
- **Mathematical statement:** If affineTraj a b x0 n = x0 for every n, then a x0 + b = x0.
- **Biological interpretation:** A trajectory that is constant at all times must start at a fixed point; the n = 1 instance exposes the update equation.
- **Assumptions:**
  - a, b, x0 : ℝ
  - ∀ n : ℕ, affineTraj a b x0 n = x0
- **Valid application example:** For a = 0.5, b = 2, x0 = 4, the trajectory is constantly 4 and indeed 0.5·4 + 2 = 4.
- **Failure condition / counterexample:** Observing equality only at n = 0 does not establish persistence. With a = 1, b = 1, x0 = 0, the state equals x0 at time 0 but is 1 at time 1, so the all-n hypothesis fails.
- **Tags:** `dynamics`, `affine`, `fixed-point`, `persistence`, `converse`

#### `BioLib.Dynamics.contraction_to_steadyState`

- **Lean name:** `BioLib.Dynamics.contraction_to_steadyState`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:113](../BioLib/Dynamics/Basic.lean#L113)
- **Mathematical statement:** If a ≠ 1, 0 ≤ a, and a < 1, then |xₙ₊₁ - s| ≤ |xₙ - s| for all n, where s = b/(1-a).
- **Biological interpretation:** In this scalar affine model, a nonnegative gain below one never increases distance to equilibrium; it is a conditional contraction statement, not a general law that negative feedback stabilizes real systems.
- **Assumptions:**
  - a, b, x0 : ℝ
  - a ≠ 1
  - 0 ≤ a
  - a < 1
  - s = steadyState a b = b/(1-a)
- **Valid application example:** With a = 0.5, b = 2, s = 4, x0 = 0, distances to 4 go from 4 to 2 to 1 and never increase.
- **Failure condition / counterexample:** With a = 2, b = 0, x0 = 1, s = 0, the distance goes from 1 to 2, violating the inequality because a < 1 fails. With a = -2, b = 0, x0 = 1, s = 0, the distance also grows to 2 because 0 ≤ a fails.
- **Tags:** `dynamics`, `affine`, `stability`, `contraction`, `substantive`

#### `BioLib.Dynamics.amplification_away_from_steadyState`

- **Lean name:** `BioLib.Dynamics.amplification_away_from_steadyState`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:136](../BioLib/Dynamics/Basic.lean#L136)
- **Mathematical statement:** If a ≠ 1 and 1 < a, then |xₙ - s| ≤ |xₙ₊₁ - s| for all n, where s = b/(1-a).
- **Biological interpretation:** A scalar affine gain above one moves deviations away from its fixed point monotonically in magnitude in this model; the equilibrium still exists but is repelling.
- **Assumptions:**
  - a, b, x0 : ℝ
  - a ≠ 1
  - 1 < a
  - s = steadyState a b
- **Valid application example:** With a = 2, b = 0, x0 = 1, s = 0, absolute deviations are 1, 2, 4, ... and never decrease.
- **Failure condition / counterexample:** With a = 0.5, b = 0, x0 = 1, s = 0, deviations are 1, 0.5, 0.25, ... and decrease, contradicting the inequality if 1 < a is dropped. At a = 1, b = 2 there is no equilibrium point from which to measure deviation.
- **Tags:** `dynamics`, `affine`, `amplification`, `instability`, `substantive`

#### `BioLib.Dynamics.threshold_preserved`

- **Lean name:** `BioLib.Dynamics.threshold_preserved`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:165](../BioLib/Dynamics/Basic.lean#L165)
- **Mathematical statement:** If a ≠ 1, 0 ≤ a, and x0 ≤ s, then xₙ ≤ s for every n, where s = b/(1-a).
- **Biological interpretation:** Within a fixed scalar affine recursion with nonnegative gain, a state at or below equilibrium never crosses above it, whether it approaches or diverges; changing the drive lies outside the theorem.
- **Assumptions:**
  - a, b, x0 : ℝ
  - a ≠ 1
  - 0 ≤ a
  - x0 ≤ steadyState a b
- **Valid application example:** With a = 2, b = 0, s = 0, x0 = -1, the states are -1, -2, -4, ... and remain at or below 0 even while diverging.
- **Failure condition / counterexample:** With a = -1, b = 0, s = 0, x0 = -1, the next state is 1 > 0, so the nonnegative-gain hypothesis fails. A time-varying change in b can also invalidate use of a single fixed threshold.
- **Tags:** `dynamics`, `affine`, `threshold`, `one-sided-persistence`, `substantive`

#### `BioLib.Dynamics.threshold_preserved_above`

- **Lean name:** `BioLib.Dynamics.threshold_preserved_above`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:178](../BioLib/Dynamics/Basic.lean#L178)
- **Mathematical statement:** If a ≠ 1, 0 ≤ a, and s ≤ x0, then s ≤ xₙ for every n, where s = b/(1-a).
- **Biological interpretation:** The symmetric threshold enclosure holds above equilibrium for a fixed affine recursion with nonnegative gain.
- **Assumptions:**
  - a, b, x0 : ℝ
  - a ≠ 1
  - 0 ≤ a
  - steadyState a b ≤ x0
- **Valid application example:** With a = 2, b = 0, s = 0, x0 = 1, the states are 1, 2, 4, ... and stay at or above 0.
- **Failure condition / counterexample:** With a = -1, b = 0, s = 0, x0 = 1, the next state is -1 < 0, so the nonnegative-gain hypothesis fails; a changed drive can also move the threshold.
- **Tags:** `dynamics`, `affine`, `threshold`, `one-sided-persistence`, `substantive`

#### `BioLib.Dynamics.monotone_in_input`

- **Lean name:** `BioLib.Dynamics.monotone_in_input`
- **Module:** `BioLib.Dynamics.Basic`
- **Lean source:** [BioLib/Dynamics/Basic.lean:192](../BioLib/Dynamics/Basic.lean#L192)
- **Mathematical statement:** If 0 ≤ a and b₁ ≤ b₂, then affineTraj a b₁ x0 n ≤ affineTraj a b₂ x0 n for every n, with the same x0.
- **Biological interpretation:** For a nonnegative affine gain, a larger constant drive yields a state at least as large at every time from the same initial state.
- **Assumptions:**
  - a : ℝ
  - 0 ≤ a
  - b₁ ≤ b₂
  - The initial state x0 is identical in the two compared trajectories
- **Valid application example:** With a = 0.5, x0 = 0, b₁ = 2, and b₂ = 4, the time-1 states are 2 ≤ 4 and time-2 states are 3 ≤ 6.
- **Failure condition / counterexample:** With a = -1, x0 = 0, b₁ = 0, b₂ = 1, the time-1 states are 0 and -1, so 0 ≤ -1 fails. The nonnegative-gain hypothesis is essential to the comparison.
- **Tags:** `dynamics`, `affine`, `monotonicity`, `dose-response`, `substantive`

### `BioLib.Causality.Basic`

Source: [BioLib/Causality/Basic.lean](../BioLib/Causality/Basic.lean) - **15 theorems** (13 column-leading, 2 `@[simp]`).

#### `BioLib.Causality.clamp_self`

- **Lean name:** `BioLib.Causality.clamp_self`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:34](../BioLib/Causality/Basic.lean#L34)
- **Mathematical statement:** clamp ρ x a x = some a for every intervention map ρ, node x, and real a.
- **Biological interpretation:** Formal semantics of assigning a hard intervention to node x; no standalone empirical claim.
- **Assumptions:**
  - V has DecidableEq
  - clamp is Function.update ρ x (some a)
- **Valid application example:** Starting from the free map where node x maps to none, clamping x to 3 makes its entry some 3.
- **Failure condition / counterexample:** No standalone biological claim. The statement concerns only x; for y ≠ x the entry remains ρ y and need not equal some a.
- **Tags:** `causality`, `intervention`, `clamp`, `helper`, `simp`

#### `BioLib.Causality.clamp_of_ne`

- **Lean name:** `BioLib.Causality.clamp_of_ne`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:38](../BioLib/Causality/Basic.lean#L38)
- **Mathematical statement:** If y ≠ x, then clamp ρ x a y = ρ y.
- **Biological interpretation:** Clamping one node changes the intervention assignment only at that node; formal helper semantics, not a biological no-off-target-effect assertion.
- **Assumptions:**
  - V has DecidableEq
  - y ≠ x
- **Valid application example:** Clamping node x to 3 leaves the free entry at y unchanged: none → none.
- **Failure condition / counterexample:** No standalone biological claim. If y = x, clamp returns some a instead of ρ x; intervening on x can still change model values at other nodes through downstream laws.
- **Tags:** `causality`, `intervention`, `clamp`, `helper`

#### `BioLib.Causality.free_apply`

- **Lean name:** `BioLib.Causality.free_apply`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:45](../BioLib/Causality/Basic.lean#L45)
- **Mathematical statement:** free v = none for every node v.
- **Biological interpretation:** Defines the observational intervention map as leaving every node unclamped; it does not imply that baseline biological values are zero.
- **Assumptions:**
  - free is defined as the constant function returning none
- **Valid application example:** For node .y of MedNode, free .y = none.
- **Failure condition / counterexample:** No standalone biological claim. A nonzero baseline comes from a model's free-value/default rules, not from this map; assigning some a at any node produces a different intervention map.
- **Tags:** `causality`, `intervention`, `baseline`, `helper`, `simp`

#### `BioLib.Causality.CausalModel.val_clamp_self`

- **Lean name:** `BioLib.Causality.CausalModel.val_clamp_self`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:59](../BioLib/Causality/Basic.lean#L59)
- **Mathematical statement:** M.val (clamp ρ x (M.val ρ x)) v = M.val ρ v for every node v.
- **Biological interpretation:** The composition axiom built into CausalModel says re-clamping a node to its current value leaves all model values unchanged; this is a structural assumption, not evidence that real interventions have no side effects.
- **Assumptions:**
  - M : CausalModel V
  - M.cons, the composition axiom, supplies the identity
  - V has DecidableEq
- **Valid application example:** In medModel 1 2, start from free, where all three node values are 0. Clamping x to its current value 0 leaves every node value at 0; equivalently, for the clamped world x = 3, re-clamping x to 3 leaves the world unchanged.
- **Failure condition / counterexample:** No standalone empirical claim. A context-dependent mechanism in which restating a node's value alters its downstream law would violate the composition field and would not be a CausalModel in this formal sense.
- **Tags:** `causality`, `intervention`, `composition`, `axiom-derived`

#### `BioLib.Causality.CausalModel.val_clamp`

- **Lean name:** `BioLib.Causality.CausalModel.val_clamp`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:65](../BioLib/Causality/Basic.lean#L65)
- **Mathematical statement:** M.val (clamp ρ x a) x = a.
- **Biological interpretation:** A hard-clamped node takes its assigned value in the model; this is the encoded hard-intervention axiom, not an empirical claim about every biological perturbation.
- **Assumptions:**
  - M : CausalModel V
  - M.hard, the hard-intervention axiom
  - V has DecidableEq
- **Valid application example:** Clamping node m to 5 yields value 5 at m in every CausalModel.
- **Failure condition / counterexample:** No standalone empirical claim. A partial or leaky perturbation that does not set the target to the assigned value is not represented by this hard clamp; effects on other nodes are unrestricted by this particular law.
- **Tags:** `causality`, `intervention`, `hard-clamp`, `axiom-derived`

#### `BioLib.Causality.CausalModel.totalEffect_eq_direct_add_indirect`

- **Lean name:** `BioLib.Causality.CausalModel.totalEffect_eq_direct_add_indirect`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:93](../BioLib/Causality/Basic.lean#L93)
- **Mathematical statement:** M.totalEffect x y a b = M.naturalDirectEffect x m y a b + M.naturalIndirectEffect x m y a b.
- **Biological interpretation:** For the library's interventional definitions, the total effect telescopes exactly into natural direct and natural indirect components; this is definition-level decomposition, not empirical proof that a chosen mediator is real or complete.
- **Assumptions:**
  - M : CausalModel V, hence hard and composition laws hold
  - Any nodes x, m, y : V and reals a, b; distinctness and linearity are not assumed
- **Valid application example:** In medModel d=1, i=2 with a=0, b=3, the total effect is (1+2)·3 = 9, the direct effect is 1·3 = 3, and the indirect effect is 2·3 = 6; 3 + 6 = 9.
- **Failure condition / counterexample:** No counterexample exists for these defined estimands inside CausalModel. The decomposition ceases to match a proposed alternative estimand if one changes the definitions or uses a response function violating composition; it also does not establish biological mediation by itself.
- **Tags:** `causality`, `mediation`, `effect-decomposition`, `intervention`, `substantive`

#### `BioLib.Causality.CausalModel.full_mediation_direct_effect_zero`

- **Lean name:** `BioLib.Causality.CausalModel.full_mediation_direct_effect_zero`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:112](../BioLib/Causality/Basic.lean#L112)
- **Mathematical statement:** If M.FullyMediates x m y, then M.naturalDirectEffect x m y a b = 0 for all a and b.
- **Biological interpretation:** If the encoded model satisfies the explicit full-mediation condition — fixing the mediator to a common value removes all dependence of y on x — then its natural direct effect is zero.
- **Assumptions:**
  - M : CausalModel V
  - M.FullyMediates x m y holds for all interventions that agree outside x and set m to the same value
  - a, b : ℝ
- **Valid application example:** For medModel 0 i, the direct coefficient is d = 0, so the model FullyMediates .x .m .y and its natural direct effect is 0 for every a and b.
- **Failure condition / counterexample:** With medModel 1 2, a = 0, b = 1, the natural direct effect is 1 ≠ 0. Full mediation fails there because the outcome retains the direct x term.
- **Tags:** `causality`, `mediation`, `full-mediation`, `direct-effect`, `substantive`

#### `BioLib.Causality.CausalModel.mediator_clamp_blocks_effect`

- **Lean name:** `BioLib.Causality.CausalModel.mediator_clamp_blocks_effect`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:137](../BioLib/Causality/Basic.lean#L137)
- **Mathematical statement:** If M.FullyMediates x m y, then for every c, a, b, M.val (clamp (clamp free x b) m c) y = M.val (clamp (clamp free x a) m c) y.
- **Biological interpretation:** Under the model's full-mediation assumption, holding the mediator at the same value c makes the outcome independent of changing x from a to b.
- **Assumptions:**
  - M : CausalModel V
  - M.FullyMediates x m y
  - c, a, b : ℝ
- **Valid application example:** For medModel 0 2, holding m at c = 5 gives outcome 10 under both x = 0 and x = 1.
- **Failure condition / counterexample:** For medModel 1 2 at c = 5, x = 0 gives outcome 10 and x = 1 gives 11; the equality fails because the model has a nonzero direct coefficient and is not fully mediated.
- **Tags:** `causality`, `mediation`, `mediator-clamp`, `intervention`, `substantive`

#### `BioLib.Causality.CausalModel.full_mediation_total_eq_indirect`

- **Lean name:** `BioLib.Causality.CausalModel.full_mediation_total_eq_indirect`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:152](../BioLib/Causality/Basic.lean#L152)
- **Mathematical statement:** If M.FullyMediates x m y, then M.totalEffect x y a b = M.naturalIndirectEffect x m y a b for all a, b.
- **Biological interpretation:** When the encoded full-mediation hypothesis holds and the direct component is zero, the total modeled effect equals the indirect component.
- **Assumptions:**
  - M : CausalModel V
  - M.FullyMediates x m y
  - a, b : ℝ
- **Valid application example:** For medModel 0 2 with a = 0, b = 3, total and indirect effects both equal 2·3 = 6.
- **Failure condition / counterexample:** For medModel 1 2 with a = 0, b = 1, total effect 3 differs from indirect effect 2; full mediation fails due to the direct path.
- **Tags:** `causality`, `mediation`, `full-mediation`, `indirect-effect`, `substantive`

#### `BioLib.Causality.CausalModel.no_effect_on_mediator_indirect_effect_zero`

- **Lean name:** `BioLib.Causality.CausalModel.no_effect_on_mediator_indirect_effect_zero`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:166](../BioLib/Causality/Basic.lean#L166)
- **Mathematical statement:** If M.NoEffectOn x m, then M.naturalIndirectEffect x m y a b = 0 for all a, b.
- **Biological interpretation:** If changing x leaves m unchanged across all interventions that agree outside x, then the defined natural indirect path through m carries zero effect in this model.
- **Assumptions:**
  - M : CausalModel V
  - M.NoEffectOn x m holds
  - a, b : ℝ
- **Valid application example:** In gateModel, taking x = .m2 and m = .m1, m1's value is independent of m2, so naturalIndirectEffect .m2 .m1 .y a b = 0 for every a and b; its gate output only uses m1 and m2 through an interaction, and under this definition the m1-held comparison cancels.
- **Failure condition / counterexample:** In medModel 1 2, x does affect m and m affects y; with a = 0, b = 1 the natural indirect effect is 2 ≠ 0 and NoEffectOn fails.
- **Tags:** `causality`, `mediation`, `zero-indirect-effect`, `intervention`, `substantive`

#### `BioLib.Causality.mkVal_hard`

- **Lean name:** `BioLib.Causality.mkVal_hard`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:194](../BioLib/Causality/Basic.lean#L194)
- **Mathematical statement:** mkVal f (Function.update ρ x (some a)) x = a.
- **Biological interpretation:** Hard-clamp semantics for the helper constructor mkVal; no standalone biological claim.
- **Assumptions:**
  - V has DecidableEq
  - f is any free-value function
  - ρ is any intervention, a : ℝ
- **Valid application example:** For any f, clamping x to 3 makes mkVal f return 3 at x because the updated entry is some 3.
- **Failure condition / counterexample:** No standalone biological claim. At another node v ≠ x the result uses either its own clamp or f; it need not equal a.
- **Tags:** `causality`, `model-builder`, `mkVal`, `helper`

#### `BioLib.Causality.mkVal_congr`

- **Lean name:** `BioLib.Causality.mkVal_congr`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:199](../BioLib/Causality/Basic.lean#L199)
- **Mathematical statement:** If ρ v = ρ' v and f ρ v = f ρ' v, then mkVal f ρ v = mkVal f ρ' v.
- **Biological interpretation:** The helper model constructor depends only on the local intervention entry and the corresponding free value; formal congruence, not a biological claim.
- **Assumptions:**
  - ρ v = ρ' v
  - f ρ v = f ρ' v
- **Valid application example:** If both interventions give none at v and f returns 0 in both worlds, both mkVal values equal 0.
- **Failure condition / counterexample:** No standalone biological claim. If f is the constant 0 and ρ v = none while ρ' v = some 1, then mkVal f ρ v = 0 but mkVal f ρ' v = 1, so the value-entry premise fails.
- **Tags:** `causality`, `model-builder`, `mkVal`, `congruence`, `helper`

#### `BioLib.Causality.mkVal_cons`

- **Lean name:** `BioLib.Causality.mkVal_cons`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:206](../BioLib/Causality/Basic.lean#L206)
- **Mathematical statement:** If f is invariant under self-clamping every node at its current mkVal value on all other nodes, then mkVal f after that self-clamp equals mkVal f before it at every v.
- **Biological interpretation:** Formal composition condition needed to assemble a CausalModel from a free-value rule; it is not an empirical intervention claim.
- **Assumptions:**
  - V has DecidableEq
  - ∀ ρ' x' v', v' ≠ x' → f (Function.update ρ' x' (some (mkVal f ρ' x'))) v' = f ρ' v'
- **Valid application example:** For a free-value rule that ignores clamp-to-current updates, such as the mediation family, mkVal is unchanged after self-clamping.
- **Failure condition / counterexample:** Let V have nodes x and y. Let f return 0 at x, and at y return 1 if x is clamped and 0 otherwise. Starting from free, mkVal f free x = 0. After clamping x to some 0, the free rule at y evaluates to 1 rather than the earlier 0, violating the required invariance and changing mkVal at y.
- **Tags:** `causality`, `model-builder`, `mkVal`, `composition`, `helper`

#### `BioLib.Causality.getD_update_ne`

- **Lean name:** `BioLib.Causality.getD_update_ne`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:228](../BioLib/Causality/Basic.lean#L228)
- **Mathematical statement:** If u ≠ x, then (Function.update ρ x (some a) u).getD d = (ρ u).getD d.
- **Biological interpretation:** Default lookup at a non-target node is unchanged by a hard clamp elsewhere; formal helper for the concrete models.
- **Assumptions:**
  - V has DecidableEq
  - u ≠ x
  - ρ : V → Option ℝ
  - a, d : ℝ
- **Valid application example:** From free with default d = 7, clamping x to 3 leaves lookup at u at 7.
- **Failure condition / counterexample:** No standalone biological claim. If u = x, the left getD is a = 3 and the right is 7, so distinctness is essential.
- **Tags:** `causality`, `option-lookup`, `clamp`, `helper`

#### `BioLib.Causality.getD_update_self`

- **Lean name:** `BioLib.Causality.getD_update_self`
- **Module:** `BioLib.Causality.Basic`
- **Lean source:** [BioLib/Causality/Basic.lean:233](../BioLib/Causality/Basic.lean#L233)
- **Mathematical statement:** (Function.update ρ x (some a) x).getD d = a.
- **Biological interpretation:** A clamped node reads back its assigned value rather than the supplied default; formal helper semantics.
- **Assumptions:**
  - V has DecidableEq
  - ρ : V → Option ℝ
  - a, d : ℝ
- **Valid application example:** Clamping x to some -2 and reading with default 7 returns -2.
- **Failure condition / counterexample:** No standalone biological claim. At u ≠ x the lookup keeps the old entry or default d, so the value a is specific to the updated node.
- **Tags:** `causality`, `option-lookup`, `clamp`, `helper`

### `BioLib.Causality.Models`

Source: [BioLib/Causality/Models.lean](../BioLib/Causality/Models.lean) - **39 theorems** (29 column-leading, 10 `@[simp]`).

#### `BioLib.Causality.Models.medFree_x`

- **Lean name:** `BioLib.Causality.Models.medFree_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:43](../BioLib/Causality/Models.lean#L43)
- **Mathematical statement:** medFree d i ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** Defines the free value of the treatment node as its intervention entry or default 0; a model-specification helper, not an empirical claim.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
  - The equation holds by the definition of medFree
- **Valid application example:** Under free, lookup at .x returns 0; under a clamp .x ↦ some 4 it returns 4.
- **Failure condition / counterexample:** No standalone biological claim. This equation by itself does not handle the downstream mediator or outcome; those are given by medFree_m and medFree_y.
- **Tags:** `causality`, `models`, `mediation-family`, `definition`, `simp`

#### `BioLib.Causality.Models.medFree_m`

- **Lean name:** `BioLib.Causality.Models.medFree_m`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:46](../BioLib/Causality/Models.lean#L46)
- **Mathematical statement:** medFree d i ρ .m = (ρ .m).getD ((ρ .x).getD 0).
- **Biological interpretation:** In the free-value rule of the mediation family, the modeled mediator follows x unless directly clamped; this is a specification choice.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** With x clamped to some 3 and m unclamped, lookup at m defaults to 3.
- **Failure condition / counterexample:** No standalone biological claim. With m clamped to some 5, the result is 5 rather than the x-default 3.
- **Tags:** `causality`, `models`, `mediation-family`, `definition`, `simp`

#### `BioLib.Causality.Models.medFree_y`

- **Lean name:** `BioLib.Causality.Models.medFree_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:49](../BioLib/Causality/Models.lean#L49)
- **Mathematical statement:** medFree d i ρ .y = d · (ρ .x).getD 0 + i · (ρ .m).getD ((ρ .x).getD 0).
- **Biological interpretation:** Defines the unclamped outcome as a linear direct-x term plus a linear mediator term; the intended synthetic mediation model, not a fit to data.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** With d = 1, i = 2, and free entries, the free outcome is 1·0 + 2·0 = 0.
- **Failure condition / counterexample:** No standalone biological claim. If x is clamped to 1 while m stays unclamped, the value is 1·1 + 2·1 = 3. A nonlinear or saturated outcome lies outside this definition.
- **Tags:** `causality`, `models`, `mediation-family`, `definition`, `simp`

#### `BioLib.Causality.Models.mkVal_medFree_x`

- **Lean name:** `BioLib.Causality.Models.mkVal_medFree_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:52](../BioLib/Causality/Models.lean#L52)
- **Mathematical statement:** mkVal (medFree d i) ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** Confirms that clamping x overrides its free value and unclamped x defaults to 0 in the helper construction.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** Under free, both sides are 0; under clamping x to 4, both sides are 4.
- **Failure condition / counterexample:** No standalone biological claim. This only identifies the x coordinate; no conclusion about m or y follows without the other model equations.
- **Tags:** `causality`, `models`, `mediation-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.mkVal_medFree_m`

- **Lean name:** `BioLib.Causality.Models.mkVal_medFree_m`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:57](../BioLib/Causality/Models.lean#L57)
- **Mathematical statement:** mkVal (medFree d i) ρ .m = (ρ .m).getD ((ρ .x).getD 0).
- **Biological interpretation:** Confirms the constructed mediation model lets m inherit x's value unless m is explicitly clamped.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** Clamping x to 3 with m unclamped gives mkVal at m equal to 3; clamping m to 5 gives 5.
- **Failure condition / counterexample:** No standalone biological claim. It says nothing about whether a biological mediator actually follows its regulator linearly or deterministically.
- **Tags:** `causality`, `models`, `mediation-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.medFree_inv`

- **Lean name:** `BioLib.Causality.Models.medFree_inv`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:63](../BioLib/Causality/Models.lean#L63)
- **Mathematical statement:** For v ≠ n, medFree d i after replacing the entry at n by some (mkVal (medFree d i) ρ n) agrees with medFree d i ρ at v.
- **Biological interpretation:** Verifies the composition/invariance premise used to build the synthetic mediation CausalModel; a proof obligation, not an empirical hypothesis test.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
  - n, v : MedNode
  - v ≠ n
- **Valid application example:** Self-clamping .x to its current value leaves the free values at .m and .y unchanged; the proof checks all nine node pairs and excludes the diagonal.
- **Failure condition / counterexample:** No standalone biological claim. If the free-value rule depended discontinuously on whether a node was marked clamped, this invariance could fail and the model-builder would reject it.
- **Tags:** `causality`, `models`, `mediation-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.medModel_val_x`

- **Lean name:** `BioLib.Causality.Models.medModel_val_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:81](../BioLib/Causality/Models.lean#L81)
- **Mathematical statement:** (medModel d i).val ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** In the synthetic linear mediation model, treatment x is its clamp or default 0.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** Under free x equals 0; with x clamped to 2 it equals 2.
- **Failure condition / counterexample:** No standalone biological claim. A real treatment with nonzero baseline or non-hard perturbation is outside this specific model.
- **Tags:** `causality`, `models`, `mediation-family`, `valuation`

#### `BioLib.Causality.Models.medModel_val_m`

- **Lean name:** `BioLib.Causality.Models.medModel_val_m`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:84](../BioLib/Causality/Models.lean#L84)
- **Mathematical statement:** (medModel d i).val ρ .m = (ρ .m).getD ((ρ .x).getD 0).
- **Biological interpretation:** The modeled mediator equals its own hard clamp if present, otherwise the treatment's intervention value or 0.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** With x clamped to 3 and m unclamped, m evaluates to 3; clamping m to 5 overrides it to 5.
- **Failure condition / counterexample:** No standalone biological claim. The synthetic relation is deterministic and slope one unless clamped; biological dose-response attenuation is not represented.
- **Tags:** `causality`, `models`, `mediation-family`, `valuation`

#### `BioLib.Causality.Models.medModel_val_y`

- **Lean name:** `BioLib.Causality.Models.medModel_val_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:87](../BioLib/Causality/Models.lean#L87)
- **Mathematical statement:** (medModel d i).val ρ .y = (ρ .y).getD (d · (ρ .x).getD 0 + i · (ρ .m).getD ((ρ .x).getD 0)).
- **Biological interpretation:** The modeled outcome is clamped if specified, otherwise a linear combination of the intervention values for x and m with default mediator inheriting x.
- **Assumptions:**
  - d, i : ℝ
  - ρ : NodeIntervention MedNode
- **Valid application example:** For d = 1, i = 2, and clamping x to 3 without clamping y or m, y evaluates to 1·3 + 2·3 = 9. Clamping y to 7 returns 7 regardless.
- **Failure condition / counterexample:** No standalone biological claim. For a nonlinear response, or when m's actual clamped downstream behavior cannot be read from the intervention entry alone, this formula is not the intended model.
- **Tags:** `causality`, `models`, `mediation-family`, `valuation`

#### `BioLib.Causality.Models.medModel_totalEffect`

- **Lean name:** `BioLib.Causality.Models.medModel_totalEffect`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:95](../BioLib/Causality/Models.lean#L95)
- **Mathematical statement:** (medModel d i).totalEffect .x .y a b = (d + i) · (b - a).
- **Biological interpretation:** In the synthetic linear mediation family, moving x from a to b changes y by the sum of direct and mediated coefficients times the treatment difference.
- **Assumptions:**
  - d, i, a, b : ℝ
  - The model is medModel d i with additive linear outcome
- **Valid application example:** For d = 1, i = 2, a = 0, b = 1, the total effect is (1+2)·(1-0) = 3.
- **Failure condition / counterexample:** For a nonlinear or saturating outcome the linear formula does not apply. Within the family, d = 1, i = -1 gives zero total effect even though both paths have nonzero coefficients, a cancellation boundary.
- **Tags:** `causality`, `models`, `mediation-family`, `total-effect`, `substantive`

#### `BioLib.Causality.Models.medModel_naturalDirectEffect`

- **Lean name:** `BioLib.Causality.Models.medModel_naturalDirectEffect`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:103](../BioLib/Causality/Models.lean#L103)
- **Mathematical statement:** (medModel d i).naturalDirectEffect .x .m .y a b = d · (b - a).
- **Biological interpretation:** The direct component is the linear direct coefficient d times the shift in x while m is held at its x = a value.
- **Assumptions:**
  - d, i, a, b : ℝ
- **Valid application example:** For d = 1, a = 0, b = 1, the natural direct effect is 1.
- **Failure condition / counterexample:** When d = 0 the direct effect is 0 (full mediation in this family). The formula has no interaction or nonlinear term; those would break applicability.
- **Tags:** `causality`, `models`, `mediation-family`, `direct-effect`, `substantive`

#### `BioLib.Causality.Models.medModel_naturalIndirectEffect`

- **Lean name:** `BioLib.Causality.Models.medModel_naturalIndirectEffect`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:111](../BioLib/Causality/Models.lean#L111)
- **Mathematical statement:** (medModel d i).naturalIndirectEffect .x .m .y a b = i · (b - a).
- **Biological interpretation:** The indirect component is the linear mediated coefficient i times the shift in x while the direct x term is compared with the mediator changed along its response.
- **Assumptions:**
  - d, i, a, b : ℝ
- **Valid application example:** For i = 2, a = 0, b = 1, the natural indirect effect is 2.
- **Failure condition / counterexample:** When i = 0 the indirect effect is 0 (no mediation through m in this family). Nonlinear or saturating propagation breaks this linear formula.
- **Tags:** `causality`, `models`, `mediation-family`, `indirect-effect`, `substantive`

#### `BioLib.Causality.Models.partial_mediation_exists`

- **Lean name:** `BioLib.Causality.Models.partial_mediation_exists`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:120](../BioLib/Causality/Models.lean#L120)
- **Mathematical statement:** There exist M : CausalModel MedNode and a, b : ℝ such that both naturalDirectEffect .x .m .y a b and naturalIndirectEffect .x .m .y a b are nonzero.
- **Biological interpretation:** The formalism admits partial mediation: a synthetic model can have both direct and mediated components, so mediation need not be all-or-nothing by construction.
- **Assumptions:**
  - Uses the library's medModel family and the stated natural-effect definitions
- **Valid application example:** The witness M = medModel 1 2 with a = 0, b = 1 has direct effect 1 ≠ 0 and indirect effect 2 ≠ 0.
- **Failure condition / counterexample:** An existential statement has no counterexample; it does not assert every model is partially mediated. For medModel 0 2, the direct effect is 0; for medModel 1 0, the indirect effect is 0.
- **Tags:** `causality`, `models`, `mediation-family`, `partial-mediation`, `existence`, `substantive`

#### `BioLib.Causality.Models.full_mediation_instance`

- **Lean name:** `BioLib.Causality.Models.full_mediation_instance`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:130](../BioLib/Causality/Models.lean#L130)
- **Mathematical statement:** For every i : ℝ, (medModel 0 i).FullyMediates .x .m .y.
- **Biological interpretation:** A synthetic fully mediated model exists: when the direct coefficient is zero, fixing the mediator at one value makes the outcome independent of x.
- **Assumptions:**
  - i : ℝ
- **Valid application example:** medModel 0 2 is fully mediated; with m fixed to 5, both x = 0 and x = 1 yield y = 10.
- **Failure condition / counterexample:** If the direct coefficient is nonzero, e.g. medModel 1 2, fixing m to 5 yields y = 10 at x = 0 and 11 at x = 1, so FullyMediates fails.
- **Tags:** `causality`, `models`, `mediation-family`, `full-mediation`, `substantive`

#### `BioLib.Causality.Models.no_mediation_instance`

- **Lean name:** `BioLib.Causality.Models.no_mediation_instance`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:137](../BioLib/Causality/Models.lean#L137)
- **Mathematical statement:** For every d, a, b : ℝ, (medModel d 0).naturalIndirectEffect .x .m .y a b = 0.
- **Biological interpretation:** In this synthetic family, setting the mediated coefficient i to zero makes the natural indirect path through m contribute zero.
- **Assumptions:**
  - d, a, b : ℝ
- **Valid application example:** medModel 3 0 with a = 0, b = 2 has indirect effect 0 while the total and direct effects are both 6.
- **Failure condition / counterexample:** For medModel 1 2 with a = 0, b = 1, the indirect effect is 2 ≠ 0; the i = 0 condition fails.
- **Tags:** `causality`, `models`, `mediation-family`, `no-mediation`, `substantive`

#### `BioLib.Causality.Models.discriminating_intervention_exists`

- **Lean name:** `BioLib.Causality.Models.discriminating_intervention_exists`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:146](../BioLib/Causality/Models.lean#L146)
- **Mathematical statement:** There exist causal models M₁, M₂ over MedNode and a real a such that M₁.val free v = M₂.val free v for every node v, while M₁.val (clamp free .x a) .y ≠ M₂.val (clamp free .x a) .y.
- **Biological interpretation:** The formal models admit pairs with identical observational values at every node that are separated by clamping x; this is a model-level identifiability limitation, not an empirical claim that observation is generally insufficient.
- **Assumptions:**
  - Uses medModel 1 0 and medModel 0 2 as the witness
  - Observational comparison means all nodes evaluated under free
  - Intervention comparison clamps x to a = 1 and evaluates y
- **Valid application example:** M₁ = medModel 1 0 and M₂ = medModel 0 2 agree at every free node (all 0 at baseline), but clamping x to 1 gives y = 1 in M₁ and y = 2 in M₂.
- **Failure condition / counterexample:** No counterexample to this existential. The boundary is methodological: if models also agree at every intervention being compared, that experiment does not separate them; for identical models no intervention can produce different outputs.
- **Tags:** `causality`, `models`, `identifiability`, `discriminating-intervention`, `existence`, `substantive`

#### `BioLib.Causality.Models.netFree_x`

- **Lean name:** `BioLib.Causality.Models.netFree_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:173](../BioLib/Causality/Models.lean#L173)
- **Mathematical statement:** netFree w₁ w₂ ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** Free-value rule for the driver node in the two-pathway synthetic model; a definition-level helper.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Under free, x evaluates to 0; with a clamp to 4 it evaluates to 4.
- **Failure condition / counterexample:** No standalone biological claim. The equation specifies only x and says nothing about either mediator or y.
- **Tags:** `causality`, `models`, `two-pathway-family`, `definition`, `simp`

#### `BioLib.Causality.Models.netFree_m1`

- **Lean name:** `BioLib.Causality.Models.netFree_m1`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:176](../BioLib/Causality/Models.lean#L176)
- **Mathematical statement:** netFree w₁ w₂ ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0).
- **Biological interpretation:** The first modeled pathway node follows x unless directly clamped in this synthetic family.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** With x clamped to 2 and m1 unclamped, m1's free value is 2.
- **Failure condition / counterexample:** No standalone biological claim. If m1 is clamped to 5 its entry overrides the x-default.
- **Tags:** `causality`, `models`, `two-pathway-family`, `definition`, `simp`

#### `BioLib.Causality.Models.netFree_m2`

- **Lean name:** `BioLib.Causality.Models.netFree_m2`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:179](../BioLib/Causality/Models.lean#L179)
- **Mathematical statement:** netFree w₁ w₂ ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0).
- **Biological interpretation:** The second modeled pathway node follows x unless directly clamped in this synthetic family.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** With x clamped to 2 and m2 unclamped, m2's free value is 2.
- **Failure condition / counterexample:** No standalone biological claim. If m2 is clamped to 5 its entry overrides the x-default.
- **Tags:** `causality`, `models`, `two-pathway-family`, `definition`, `simp`

#### `BioLib.Causality.Models.netFree_y`

- **Lean name:** `BioLib.Causality.Models.netFree_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:182](../BioLib/Causality/Models.lean#L182)
- **Mathematical statement:** netFree w₁ w₂ ρ .y = w₁ · (ρ .m1).getD ((ρ .x).getD 0) + w₂ · (ρ .m2).getD ((ρ .x).getD 0).
- **Biological interpretation:** Defines the unclamped outcome as an additive weighted sum of the two modeled pathways, with each unclamped mediator defaulting to x.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Under free with weights 3 and -1, both mediators default to 0 and y = 0. Clamping x to 2 without clamping mediators gives y = 3·2 + (-1)·2 = 4.
- **Failure condition / counterexample:** No standalone biological claim. Additivity is specific to this model; a nonlinear interaction between pathways would require a different rule.
- **Tags:** `causality`, `models`, `two-pathway-family`, `definition`, `simp`

#### `BioLib.Causality.Models.mkVal_netFree_x`

- **Lean name:** `BioLib.Causality.Models.mkVal_netFree_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:186](../BioLib/Causality/Models.lean#L186)
- **Mathematical statement:** mkVal (netFree w₁ w₂) ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** Confirms hard-clamp/default evaluation of the driver x in the constructed two-pathway model.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Under free the value is 0; with x clamped to 4 it is 4.
- **Failure condition / counterexample:** No standalone biological claim. Only the x coordinate is identified here.
- **Tags:** `causality`, `models`, `two-pathway-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.mkVal_netFree_m1`

- **Lean name:** `BioLib.Causality.Models.mkVal_netFree_m1`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:191](../BioLib/Causality/Models.lean#L191)
- **Mathematical statement:** mkVal (netFree w₁ w₂) ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0).
- **Biological interpretation:** Confirms clamp-or-inherit-x evaluation of the first mediator in the constructed two-pathway model.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Clamping x to 2 with m1 unclamped yields 2; clamping m1 to 5 yields 5.
- **Failure condition / counterexample:** No standalone biological claim. It does not assert that a real pathway node equals its upstream driver.
- **Tags:** `causality`, `models`, `two-pathway-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.mkVal_netFree_m2`

- **Lean name:** `BioLib.Causality.Models.mkVal_netFree_m2`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:196](../BioLib/Causality/Models.lean#L196)
- **Mathematical statement:** mkVal (netFree w₁ w₂) ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0).
- **Biological interpretation:** Confirms clamp-or-inherit-x evaluation of the second mediator in the constructed two-pathway model.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Clamping x to 2 with m2 unclamped yields 2; clamping m2 to 5 yields 5.
- **Failure condition / counterexample:** No standalone biological claim. It does not assert that a real pathway node equals its upstream driver.
- **Tags:** `causality`, `models`, `two-pathway-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.netFree_inv`

- **Lean name:** `BioLib.Causality.Models.netFree_inv`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:201](../BioLib/Causality/Models.lean#L201)
- **Mathematical statement:** For v ≠ n, netFree w₁ w₂ after replacing the entry at n by some (mkVal (netFree w₁ w₂) ρ n) agrees with netFree w₁ w₂ ρ at v.
- **Biological interpretation:** Verifies the composition invariant needed to construct the synthetic two-pathway CausalModel.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
  - n, v : NetNode
  - v ≠ n
- **Valid application example:** Self-clamping the driver or either mediator at its current value leaves the other nodes' free values unchanged; the proof covers all sixteen ordered node pairs, excluding the diagonal.
- **Failure condition / counterexample:** No standalone biological claim. A free-value rule that changed regime when a node is self-clamped would fail this proof obligation.
- **Tags:** `causality`, `models`, `two-pathway-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.netModel_val_x`

- **Lean name:** `BioLib.Causality.Models.netModel_val_x`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:227](../BioLib/Causality/Models.lean#L227)
- **Mathematical statement:** (netModel w₁ w₂).val ρ .x = (ρ .x).getD 0.
- **Biological interpretation:** Driver value in the two-pathway synthetic model is its hard clamp or default 0.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** Under free x = 0; clamped to 4 it equals 4.
- **Failure condition / counterexample:** No standalone biological claim. Nonzero baseline or nonlinear drive is not supplied by this coordinate rule.
- **Tags:** `causality`, `models`, `two-pathway-family`, `valuation`

#### `BioLib.Causality.Models.netModel_val_m1`

- **Lean name:** `BioLib.Causality.Models.netModel_val_m1`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:230](../BioLib/Causality/Models.lean#L230)
- **Mathematical statement:** (netModel w₁ w₂).val ρ .m1 = (ρ .m1).getD ((ρ .x).getD 0).
- **Biological interpretation:** First mediator value is its clamp or the driver's intervention value or 0.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** With x clamped to 2 and m1 unclamped, m1 evaluates to 2; clamping m1 to 5 overrides it.
- **Failure condition / counterexample:** No standalone biological claim. A biological pathway with its own regulation or basal synthesis is not modeled by this simple default.
- **Tags:** `causality`, `models`, `two-pathway-family`, `valuation`

#### `BioLib.Causality.Models.netModel_val_m2`

- **Lean name:** `BioLib.Causality.Models.netModel_val_m2`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:233](../BioLib/Causality/Models.lean#L233)
- **Mathematical statement:** (netModel w₁ w₂).val ρ .m2 = (ρ .m2).getD ((ρ .x).getD 0).
- **Biological interpretation:** Second mediator value is its clamp or the driver's intervention value or 0.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** With x clamped to 2 and m2 unclamped, m2 evaluates to 2; clamping m2 to 5 overrides it.
- **Failure condition / counterexample:** No standalone biological claim. A biological pathway with its own regulation or basal synthesis is not modeled by this simple default.
- **Tags:** `causality`, `models`, `two-pathway-family`, `valuation`

#### `BioLib.Causality.Models.netModel_val_y`

- **Lean name:** `BioLib.Causality.Models.netModel_val_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:236](../BioLib/Causality/Models.lean#L236)
- **Mathematical statement:** (netModel w₁ w₂).val ρ .y = (ρ .y).getD (w₁ · (ρ .m1).getD ((ρ .x).getD 0) + w₂ · (ρ .m2).getD ((ρ .x).getD 0)).
- **Biological interpretation:** Outcome value is its hard clamp if present, otherwise the additive weighted contributions of the two modeled mediator entries.
- **Assumptions:**
  - w₁, w₂ : ℝ
  - ρ : NodeIntervention NetNode
- **Valid application example:** With w₁ = 3, w₂ = -1, clamping x to 2 and leaving y,m1,m2 unclamped gives y = 3·2 + (-1)·2 = 4.
- **Failure condition / counterexample:** No standalone biological claim. The linear form omits saturation, interaction, and feedback; clamping y overrides the formula with the assigned value.
- **Tags:** `causality`, `models`, `two-pathway-family`, `valuation`

#### `BioLib.Causality.Models.netModel_totalEffect`

- **Lean name:** `BioLib.Causality.Models.netModel_totalEffect`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:244](../BioLib/Causality/Models.lean#L244)
- **Mathematical statement:** (netModel w₁ w₂).totalEffect .x .y a b = (w₁ + w₂) · (b - a).
- **Biological interpretation:** In the additive two-pathway family, the total effect sums the two pathway weights times the driver shift; opposing weights can cancel.
- **Assumptions:**
  - w₁, w₂, a, b : ℝ
- **Valid application example:** For w₁ = 3, w₂ = -1, a = 0, b = 1, the total effect is (3 - 1)·1 = 2.
- **Failure condition / counterexample:** For w₁ = 1, w₂ = -1, a = 0, b = 1, the total effect is 0 even though both weights are nonzero. The formula is specific to additive weighting and fails for nonlinear interactions.
- **Tags:** `causality`, `models`, `two-pathway-family`, `total-effect`, `substantive`

#### `BioLib.Causality.Models.redundant_pathway_intervention`

- **Lean name:** `BioLib.Causality.Models.redundant_pathway_intervention`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:256](../BioLib/Causality/Models.lean#L256)
- **Mathematical statement:** For the two-pathway model, (val after x = b and m1 = a at y) − (val after x = a and m1 = a at y) = w₂ · (b - a).
- **Biological interpretation:** Holding the first mediator fixed removes its own linear contribution and leaves exactly the modeled second pathway's share; an intact parallel arm can still carry a response.
- **Assumptions:**
  - w₁, w₂, a, b : ℝ
  - netModel uses additive pathway weights
- **Valid application example:** With w₁ = 2, w₂ = 3, a = 0, b = 1, clamping m1 to 0 while moving x from 0 to 1 changes y by 3·(1-0) = 3, the w₂ share.
- **Failure condition / counterexample:** If w₂ = 0, the residual response is 0 even though the formula holds; blocking the first arm then leaves no active response through the second. In a model with interactions rather than additive weights, this residual formula does not apply.
- **Tags:** `causality`, `models`, `two-pathway-family`, `redundancy`, `intervention`, `substantive`

#### `BioLib.Causality.Models.competing_pathway_sign_indeterminacy`

- **Lean name:** `BioLib.Causality.Models.competing_pathway_sign_indeterminacy`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:268](../BioLib/Causality/Models.lean#L268)
- **Mathematical statement:** There exist M₁, M₂ : CausalModel NetNode and a, b : ℝ such that M₁.totalEffect .x .y a b > 0 and M₂.totalEffect .x .y a b < 0.
- **Biological interpretation:** The same two-parallel-pathway wiring can have opposite net-effect signs in this synthetic family when pathway weights differ; the graph alone does not determine the sign.
- **Assumptions:**
  - Both witnesses use netModel with the same graph structure
  - a = 0, b = 1
  - Weights may be positive or negative
- **Valid application example:** M₁ = netModel 3 (-1) gives total effect 2 > 0; M₂ = netModel 1 (-3) gives total effect -2 < 0 at a = 0, b = 1.
- **Failure condition / counterexample:** No counterexample to this existential. If all pathway weights are constrained nonnegative and b > a, the total effect in this additive family is nonnegative; setting a = b gives zero in every model.
- **Tags:** `causality`, `models`, `two-pathway-family`, `sign-indeterminacy`, `existence`, `substantive`

#### `BioLib.Causality.Models.gateFree_m1`

- **Lean name:** `BioLib.Causality.Models.gateFree_m1`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:291](../BioLib/Causality/Models.lean#L291)
- **Mathematical statement:** gateFree ρ .m1 = (ρ .m1).getD 0.
- **Biological interpretation:** Free-value rule for the first input of the synthetic Boolean AND gate.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
  - gateFree is defined by pattern matching on GateNode
- **Valid application example:** Under free m1 = 0; with m1 clamped to 1 it evaluates to 1.
- **Failure condition / counterexample:** No standalone biological claim. This coordinate equation alone does not describe the gate output.
- **Tags:** `causality`, `models`, `gate-family`, `definition`, `simp`

#### `BioLib.Causality.Models.gateFree_m2`

- **Lean name:** `BioLib.Causality.Models.gateFree_m2`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:294](../BioLib/Causality/Models.lean#L294)
- **Mathematical statement:** gateFree ρ .m2 = (ρ .m2).getD 0.
- **Biological interpretation:** Free-value rule for the second input of the synthetic Boolean AND gate.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
  - gateFree is defined by pattern matching on GateNode
- **Valid application example:** Under free m2 = 0; with m2 clamped to 1 it evaluates to 1.
- **Failure condition / counterexample:** No standalone biological claim. This coordinate equation alone does not describe the gate output.
- **Tags:** `causality`, `models`, `gate-family`, `definition`, `simp`

#### `BioLib.Causality.Models.gateFree_y`

- **Lean name:** `BioLib.Causality.Models.gateFree_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:297](../BioLib/Causality/Models.lean#L297)
- **Mathematical statement:** gateFree ρ .y = if ((ρ .m1).getD 0 = 1 and (ρ .m2).getD 0 = 1) then 1 else 0.
- **Biological interpretation:** The unclamped gate output is 1 exactly when both input intervention entries evaluate to 1, otherwise 0; an AND interaction toy model.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
- **Valid application example:** With m1 and m2 clamped to 1, gateFree y = 1; with only m1 clamped to 1 and m2 free, it is 0.
- **Failure condition / counterexample:** No standalone biological claim. Any input value other than exactly 1, including 2 or a fractional level, produces output 0 under this rule.
- **Tags:** `causality`, `models`, `gate-family`, `definition`, `simp`

#### `BioLib.Causality.Models.mkVal_gateFree_m1`

- **Lean name:** `BioLib.Causality.Models.mkVal_gateFree_m1`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:300](../BioLib/Causality/Models.lean#L300)
- **Mathematical statement:** mkVal gateFree ρ .m1 = (ρ .m1).getD 0.
- **Biological interpretation:** Confirms first-input evaluation in the constructed gate CausalModel.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
- **Valid application example:** Free gives 0; clamping m1 to 1 gives 1.
- **Failure condition / counterexample:** No standalone biological claim. Only the first input is identified.
- **Tags:** `causality`, `models`, `gate-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.mkVal_gateFree_m2`

- **Lean name:** `BioLib.Causality.Models.mkVal_gateFree_m2`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:305](../BioLib/Causality/Models.lean#L305)
- **Mathematical statement:** mkVal gateFree ρ .m2 = (ρ .m2).getD 0.
- **Biological interpretation:** Confirms second-input evaluation in the constructed gate CausalModel.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
- **Valid application example:** Free gives 0; clamping m2 to 1 gives 1.
- **Failure condition / counterexample:** No standalone biological claim. Only the second input is identified.
- **Tags:** `causality`, `models`, `gate-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.gateFree_inv`

- **Lean name:** `BioLib.Causality.Models.gateFree_inv`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:310](../BioLib/Causality/Models.lean#L310)
- **Mathematical statement:** For v ≠ n, gateFree after replacing the entry at n by some (mkVal gateFree ρ n) agrees with gateFree ρ at v.
- **Biological interpretation:** Verifies the composition invariant needed to construct the synthetic gate CausalModel.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
  - n, v : GateNode
  - v ≠ n
- **Valid application example:** Self-clamping an input at its current value leaves the other input and the AND output's free rule unchanged; the proof checks all nine ordered pairs excluding the diagonal.
- **Failure condition / counterexample:** No standalone biological claim. A rule whose output changed merely because an input was re-identified as clamped would fail this obligation.
- **Tags:** `causality`, `models`, `gate-family`, `model-builder`, `helper`

#### `BioLib.Causality.Models.gateModel_val_y`

- **Lean name:** `BioLib.Causality.Models.gateModel_val_y`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:328](../BioLib/Causality/Models.lean#L328)
- **Mathematical statement:** gateModel.val ρ .y = (ρ .y).getD (if ((ρ .m1).getD 0 = 1 and (ρ .m2).getD 0 = 1) then 1 else 0).
- **Biological interpretation:** Outcome of the gate model is its hard clamp if present, otherwise the Boolean AND of the two input entries.
- **Assumptions:**
  - ρ : NodeIntervention GateNode
- **Valid application example:** Free gives y = 0; clamping both inputs to 1 gives y = 1; clamping y itself to 7 returns 7.
- **Failure condition / counterexample:** No standalone biological claim. A real graded response or a different threshold is not this toy model, and a hard output clamp overrides the AND rule.
- **Tags:** `causality`, `models`, `gate-family`, `valuation`

#### `BioLib.Causality.Models.conditional_synthetic_dependency`

- **Lean name:** `BioLib.Causality.Models.conditional_synthetic_dependency`
- **Module:** `BioLib.Causality.Models`
- **Lean source:** [BioLib/Causality/Models.lean:343](../BioLib/Causality/Models.lean#L343)
- **Mathematical statement:** There exists a causal model M over GateNode such that clamping m1 to 1 alone leaves y at baseline, clamping m2 to 1 alone leaves y at baseline, but clamping both to 1 makes y differ from baseline.
- **Biological interpretation:** The synthetic gate model exhibits a purely formal AND-like interaction: neither single-input perturbation changes the default output, while the joint perturbation does. It shows why separate single-node irrelevance results do not automatically compose without an interaction assumption.
- **Assumptions:**
  - Uses gateModel with default inputs and output 0
  - The intervention order clamps m1 then m2 and evaluates y
  - Equality is with the free baseline
- **Valid application example:** In gateModel, free y = 0; clamping only m1 to 1 gives y = 0; clamping only m2 to 1 gives y = 0; clamping both m1 and m2 to 1 gives y = 1 ≠ 0.
- **Failure condition / counterexample:** For an additive model y = m1 + m2 from zero baseline, clamping either input to 1 already changes y to 1, so the single-intervention equality premise fails. The theorem does not say each input is individually irrelevant under all contexts, only at the tested single-clamp settings.
- **Tags:** `causality`, `models`, `gate-family`, `synthetic-dependency`, `counterexample`, `substantive`

### `BioLib.Identifiability.Basic`

Source: [BioLib/Identifiability/Basic.lean](../BioLib/Identifiability/Basic.lean) - **7 theorems** (7 column-leading, 0 `@[simp]`).

#### `BioLib.Identifiability.not_identifiable_of_witness`

- **Lean name:** `BioLib.Identifiability.not_identifiable_of_witness`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:37](../BioLib/Identifiability/Basic.lean#L37)
- **Mathematical statement:** If obs p₁ = obs p₂ and p₁ ≠ p₂, then ¬ Function.Injective obs.
- **Biological interpretation:** If two distinct parameter settings yield the same complete deterministic readout of an experiment, that readout does not identify which setting generated it.
- **Assumptions:**
  - obs : ObsModel P O is a function from parameters to readouts
  - obs p₁ = obs p₂
  - p₁ ≠ p₂
- **Valid application example:** For obs(p₁,p₂) = p₁·p₂, the distinct parameter pairs (1,6) and (2,3) both yield readout 6, so obs is not injective.
- **Failure condition / counterexample:** If the readout map is injective, such as obs p = p on parameters indexed by reals, no distinct collision witness exists and the parameters are identifiable from that readout. A witness with p₁ = p₂ also provides no distinction.
- **Tags:** `identifiability`, `observation-model`, `non-identifiability`, `witness`, `substantive`

#### `BioLib.Identifiability.symmetry_implies_not_identifiable`

- **Lean name:** `BioLib.Identifiability.symmetry_implies_not_identifiable`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:47](../BioLib/Identifiability/Basic.lean#L47)
- **Mathematical statement:** If obs(act g p) = obs p for every g and p, and act g p ≠ p for some g and p, then ¬ Function.Injective obs.
- **Biological interpretation:** A parameter symmetry that preserves all readouts while moving at least one parameter makes those settings structurally indistinguishable in the observation model.
- **Assumptions:**
  - obs : P → O
  - act : G → P → P
  - ∀ g p, obs(act g p) = obs p
  - There exist g,p with act g p ≠ p; no algebraic group laws are required by the Lean statement
- **Valid application example:** Let P = ℝ × ℝ, O = ℝ, obs(a,b) = a·b, and G be the subtype of nonzero real scales. Define act g (a,b) = (g·a, b/g). For g = 2 and p = (3,4), obs(6,2) = 12 = obs(3,4), while (6,2) ≠ (3,4).
- **Failure condition / counterexample:** If the only allowed action fixes every parameter, the moving-parameter premise fails. If the readout is not invariant, e.g. obs(a,b) = a under swapping coordinates, then act (1,2) = (2,1) changes the readout from 1 to 2, so the invariance hypothesis fails.
- **Tags:** `identifiability`, `symmetry`, `non-identifiability`, `invariance`, `substantive`

#### `BioLib.Identifiability.product_observation_not_injective`

- **Lean name:** `BioLib.Identifiability.product_observation_not_injective`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:57](../BioLib/Identifiability/Basic.lean#L57)
- **Mathematical statement:** ¬ Function.Injective (fun p : ℝ × ℝ => p.1 * p.2).
- **Biological interpretation:** An experiment whose only deterministic readout is the product of two real rate parameters does not separate all parameter pairs; (1,6) and (2,3) are observationally equivalent under this readout.
- **Assumptions:**
  - Both rate parameters range over all real pairs
  - The only readout is their product
- **Valid application example:** The distinct pairs (1,6) and (2,3) both map to 6 under this observation.
- **Failure condition / counterexample:** This product map is not injective as proven. Adding another readout such as the first factor can separate these pairs; e.g. (p₁,p₂) ↦ (p₁,p₁p₂) is injective when p₁ is nonzero, so the limitation is relative to the chosen readout.
- **Tags:** `identifiability`, `rate-constants`, `product-readout`, `non-identifiability`, `substantive`

#### `BioLib.Identifiability.scaling_leaves_product_invariant`

- **Lean name:** `BioLib.Identifiability.scaling_leaves_product_invariant`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:69](../BioLib/Identifiability/Basic.lean#L69)
- **Mathematical statement:** If g ≠ 0 and p = (p.1,p.2), then (g · p.1) · (p.2 / g) = p.1 · p.2.
- **Biological interpretation:** Rescaling two factors in opposite directions leaves their product unchanged; this formal symmetry underlies the product-readout identifiability obstruction.
- **Assumptions:**
  - g ≠ 0
  - p : ℝ × ℝ
- **Valid application example:** With g = 2 and p = (3,4), the rescaled product is (6)·(2) = 12, equal to 3·4.
- **Failure condition / counterexample:** At g = 0 the division is degenerate in Lean's totalized reals: with p = (1,2), the left side is (0·1)·(2/0) = 0 while the right side is 2. The nonzero-g hypothesis is essential to the algebraic cancellation.
- **Tags:** `identifiability`, `symmetry`, `scaling`, `product-readout`, `substantive`

#### `BioLib.Identifiability.scaling_moves_parameters`

- **Lean name:** `BioLib.Identifiability.scaling_moves_parameters`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:77](../BioLib/Identifiability/Basic.lean#L77)
- **Mathematical statement:** If g ≠ 1 and c ≠ 0, then (g · c, x / g) ≠ (c, x).
- **Biological interpretation:** For a nonzero rate constant, a scaling factor different from one produces a genuinely different parameter pair, so the product-preserving symmetry is nontrivial on such parameters.
- **Assumptions:**
  - g, c, x : ℝ
  - g ≠ 1
  - c ≠ 0
- **Valid application example:** With g = 2, c = 3, x = 6, the pair (6,3) differs from (3,6).
- **Failure condition / counterexample:** At g = 1 the transformed pair equals (c,x). At c = 0, g = 2, and x = 0, the transformed pair (0,0) equals the original (0,0), so the nonzero-rate-constant condition is needed for movement.
- **Tags:** `identifiability`, `symmetry`, `scaling`, `rate-constants`

#### `BioLib.Identifiability.identifiable_projection`

- **Lean name:** `BioLib.Identifiability.identifiable_projection`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:91](../BioLib/Identifiability/Basic.lean#L91)
- **Mathematical statement:** If obs p = g (φ p) for all p, g is injective, and obs p₁ = obs p₂, then φ p₁ = φ p₂.
- **Biological interpretation:** When an injective encoding g is applied to a summary φ, the observed equality identifies exactly the summary value φ(p); parameters within a fiber of φ need not be separated by this experiment.
- **Assumptions:**
  - ∀ p, obs p = g (φ p)
  - g : Q → O is injective
  - obs p₁ = obs p₂
- **Valid application example:** Let φ(p) = p₁·p₂, g be the identity on ℝ, and obs(p) = p₁·p₂. Equal products force equal φ-values; (1,6) and (2,3) have the same φ-value 6 even though the parameter pairs differ.
- **Failure condition / counterexample:** If g is not injective, the conclusion can fail: with g(y) = y² on ℝ, φ(p) = p, p₁ = -1 and p₂ = 1 both give obs = 1 but φ(p₁) ≠ φ(p₂). If obs does not factor through g and φ, the hypothesis itself fails.
- **Tags:** `identifiability`, `factorization`, `projection`, `observation-model`, `substantive`

#### `BioLib.Identifiability.intervention_necessary_for_identifiability`

- **Lean name:** `BioLib.Identifiability.intervention_necessary_for_identifiability`
- **Module:** `BioLib.Identifiability.Basic`
- **Lean source:** [BioLib/Identifiability/Basic.lean:103](../BioLib/Identifiability/Basic.lean#L103)
- **Mathematical statement:** There exist causal models M₁, M₂ over MedNode such that M₁.val free v = M₂.val free v for all v, but M₁.val (clamp free n a) .y ≠ M₂.val (clamp free n a) .y for some node n and real a.
- **Biological interpretation:** The model class contains pairs with identical observational node values that one hard intervention separates; observational equivalence alone is insufficient to identify the mechanism for these pairs, while the exhibited clamping experiment distinguishes them.
- **Assumptions:**
  - Uses CausalModel MedNode and medModel from BioLib.Causality.Models
  - Observation means every node under free
  - The separating intervention from the witness clamps n = .x to a = 1
- **Valid application example:** M₁ = medModel 1 0 and M₂ = medModel 0 2 both yield (x,m,y) = (0,0,0) under free, but after clamping x to 1 their y-values are 1 and 2, respectively, so the intervention separates them.
- **Failure condition / counterexample:** No counterexample to this existential. It does not claim every observational-equivalence pair is separated by every intervention: identical models agree everywhere, and the pair may also agree under a clamp that is not discriminating. It also does not make the intervention’s output sufficient to identify all parameters of an arbitrary model.
- **Tags:** `identifiability`, `causality`, `intervention`, `observation-equivalence`, `existence`, `substantive`


## Phase III additions

Five reusable, scoped templates were added for deterministic authoritative-record encodings: `negative_edge_decreases`, `positive_edge_increases`, `two_negative_edges_compose_increasing`, `mass_action_positive_two_reactants`, and `steadyState_monotone_in_drive`. They formalize conditional sign, mass-action and steady-state behavior; none asserts that an empirical database relation or experimental mechanism is universally true.
