import BioLib.Foundations.Sum

/-!
# Transport

Movement of material between compartments, and transfer of conclusions between contexts.

## Main results

* `BioLib.Transport.transfer_conserves_total` — moving material from one compartment to
  another leaves the system total unchanged.
* `BioLib.Transport.foldl_transfer_conserve` — the same holds for any sequence of transfers.
* `BioLib.Transport.effect_sign_transfer` — a conclusion about the *direction* of an effect
  survives a context bridge that preserves responses.

The last result is deliberately narrow. A bridge that preserves responses preserves
magnitudes too, but the sign statement is the one that survives a change of species, tissue
or time window in practice, and it is the one the discovery engine is allowed to transfer
across contexts.
-/

namespace BioLib.Transport

open Finset

/-- Move `δ` from compartment `c₁` to compartment `c₂`, leaving every other compartment
    untouched. -/
def transfer {C : Type} [DecidableEq C] (x : C → ℝ) (c₁ c₂ : C) (δ : ℝ) : C → ℝ :=
  Function.update (Function.update x c₁ (x c₁ - δ)) c₂ (x c₂ + δ)

/-- **Transport conserves the total.**

Moving material between two distinct compartments cannot change the system total. This is
the property that makes a compartment model a bookkeeping device: whatever leaves one
compartment appears in another, so a local redistribution has no global mass effect. -/
theorem transfer_conserves_total {C : Type} [Fintype C] [DecidableEq C] (x : C → ℝ)
    (c₁ c₂ : C) (hc : c₁ ≠ c₂) (δ : ℝ) :
    (∑ k, transfer x c₁ c₂ δ k) = ∑ k, x k := by
  unfold transfer
  have h1 := BioLib.Foundations.sum_update_of_eq (Function.update x c₁ (x c₁ - δ)) c₂ (x c₂ + δ)
  have h2 := BioLib.Foundations.sum_update_of_eq x c₁ (x c₁ - δ)
  have h3 : Function.update x c₁ (x c₁ - δ) c₂ = x c₂ :=
    Function.update_of_ne hc.symm (x c₁ - δ) x
  rw [h3] at h1
  linarith

/-- **Repeated transfers conserve the total.**

Any sequence of transfers between distinct compartments leaves the system total unchanged,
regardless of the amounts moved or the order in which they move. -/
theorem foldl_transfer_conserve {C : Type} [Fintype C] [DecidableEq C] (x : C → ℝ) :
    ∀ (ts : List (C × C × ℝ)), (∀ p ∈ ts, p.1 ≠ p.2.1) →
      (∑ k, (ts.foldl (fun acc p => transfer acc p.1 p.2.1 p.2.2) x) k) = ∑ k, x k
  | [], _ => rfl
  | p :: ts, h => by
      simp only [List.foldl_cons]
      have hne : p.1 ≠ p.2.1 := h p (by simp)
      have hts : ∀ q ∈ ts, q.1 ≠ q.2.1 := fun q hq => h q (by simp [hq])
      rw [foldl_transfer_conserve (transfer x p.1 p.2.1 p.2.2) ts hts]
      exact transfer_conserves_total x p.1 p.2.1 hne p.2.2

/-! ## Context transfer -/

/-- **A directional conclusion survives a context bridge.**

If a context bridge preserves the response of every entity to every intervention, then a
positive effect in one context is a positive effect in the other. The bridge is an explicit
object with an explicit proof obligation, which is what keeps cross-context reasoning from
silently smuggling an assumption. -/
theorem effect_sign_transfer {M₁ M₂ : BiologicalModel} (B : ContextBridge M₁ M₂)
    (i : Intervention) (e : EntityId) (t : Time) (h : 0 < M₁.effect i e t) :
    0 < M₂.effect i (B.map e) t := by
  rw [effect_transfer B i e t]
  exact h

end BioLib.Transport
