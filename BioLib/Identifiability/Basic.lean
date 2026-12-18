import BioLib.Causality.Models

/-!
# Identifiability

Which parameters an experiment can determine, and which it cannot.

The central object is an observation model `obs : P → O`: parameters in, readouts out. A
parameter is identifiable exactly when `obs` separates it from every other parameter, i.e.
when `obs` is injective.

## Main results

* `BioLib.Identifiability.not_identifiable_of_witness` — two distinct parameters with the
  same readout make the experiment unable to separate them.
* `BioLib.Identifiability.symmetry_implies_not_identifiable` — a symmetry of the model that
  leaves every readout unchanged makes the parameters structurally non-identifiable.
* `BioLib.Identifiability.product_observation_not_injective` — an observation that depends
  only on a product of two rate constants cannot identify the constants separately.
* `BioLib.Identifiability.intervention_necessary_for_identifiability` — there are causal
  models that no observational measurement separates but a single intervention does.
-/

namespace BioLib.Identifiability

open BioLib.Causality
open BioLib.Causality.Models

/-- An observation model: model parameters in, experimental readouts out. -/
abbrev ObsModel (P O : Type) := P → O

/-- **Non-identifiability from a witness.**

If two distinct parameters produce the same readout, no repetition of that experiment can
separate them. The readout is a complete description of what the experiment can see, so a
collision is decisive. -/
theorem not_identifiable_of_witness {P O : Type} (obs : ObsModel P O) (p₁ p₂ : P)
    (hobs : obs p₁ = obs p₂) (hne : p₁ ≠ p₂) : ¬ Function.Injective obs := by
  intro hinj
  exact hne (hinj hobs)

/-- **Structural non-identifiability from a symmetry.**

If a group action leaves every readout unchanged and moves at least one parameter, then the
parameters are not identifiable. This is the general form of the usual argument: reparamet-
rising the model without changing any prediction destroys identifiability. -/
theorem symmetry_implies_not_identifiable {P O G : Type} (obs : ObsModel P O)
    (act : G → P → P) (hinv : ∀ (g : G) (p : P), obs (act g p) = obs p)
    (g : G) (p : P) (hne : act g p ≠ p) : ¬ Function.Injective obs := by
  intro hinj
  exact hne (hinj (hinv g p))

/-- **A product observation cannot identify its factors.**

An experiment that reads out only the product of two rate constants cannot determine either
constant. Scaling one up and the other down is invisible to it. -/
theorem product_observation_not_injective :
    ¬ Function.Injective (fun p : ℝ × ℝ => p.1 * p.2) := by
  refine not_identifiable_of_witness _ (1, 6) (2, 3) ?_ ?_
  · norm_num
  · intro h
    have h1 := congrArg Prod.fst h
    norm_num at h1

/-- **Scaling symmetry leaves a product observation invariant.**

Rescaling one factor by `g` and the other by `1 / g` leaves the product untouched, for every
nonzero `g`. -/
theorem scaling_leaves_product_invariant (g : ℝ) (hg : g ≠ 0) (p : ℝ × ℝ) :
    (g * p.1) * (p.2 / g) = p.1 * p.2 := by
  field_simp [hg]

/-- **The scaling symmetry really moves the parameters.**

For a nonzero rate constant and a scaling factor other than one, the rescaled parameter pair
differs from the original, so the symmetry is not the trivial one. -/
theorem scaling_moves_parameters (g c x : ℝ) (hg : g ≠ 1) (hc : c ≠ 0) :
    (g * c, x / g) ≠ (c, x) := by
  intro h
  have h1 : g * c = c := congrArg Prod.fst h
  have h2 : (g - 1) * c = 0 := by linarith
  rcases mul_eq_zero.mp h2 with h3 | h3
  · exact hg (by linarith)
  · exact hc h3

/-- **The identifiable projection.**

If the observation factors through a map `φ` and the second factor is injective, then the
observation determines `φ(p)` exactly. Parameters that differ only inside a fiber of `φ` are
equivalent for this experiment; `φ` is the part of the model the experiment can see. -/
theorem identifiable_projection {P O Q : Type} (obs : ObsModel P O) (φ : P → Q) (g : Q → O)
    (hobs : ∀ p, obs p = g (φ p)) (hg : Function.Injective g) (p₁ p₂ : P)
    (heq : obs p₁ = obs p₂) : φ p₁ = φ p₂ := by
  rw [hobs p₁, hobs p₂] at heq
  exact hg heq

/-- **Interventions can be necessary for identifiability.**

There is a pair of causal models that agree on every observational value and are separated
by a single intervention. Observation alone cannot identify the mechanism; an experiment
that clamps a node can. This is the identifiability counterpart of the discriminating-
intervention counterexample. -/
theorem intervention_necessary_for_identifiability :
    ∃ (M₁ M₂ : CausalModel MedNode),
      (∀ v, M₁.val free v = M₂.val free v) ∧
      (∃ (n : MedNode) (a : ℝ), M₁.val (clamp free n a) .y ≠ M₂.val (clamp free n a) .y) := by
  obtain ⟨M₁, M₂, a, hobs, hint⟩ := discriminating_intervention_exists
  exact ⟨M₁, M₂, hobs, ⟨.x, a, hint⟩⟩

end BioLib.Identifiability
