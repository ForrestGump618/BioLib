import BioLib.Dynamics.Basic
import BioLib.Foundations.Basic
open BioLib.Dynamics

/-!
# Phase III reusable templates

Small composable theorems used when deterministic authoritative-database records are
translated into explicit model assumptions. They do not state that a database relation is
true; they state what follows *if* it is represented by the named model.
-/

namespace BioLib.PhaseIII

/-- A one-input affine dose/response edge: output = weight * input + bias. -/
def affineResponse (weight bias input : ℝ) : ℝ := weight * input + bias

/-- A negative edge reverses the ordering of its input. -/
theorem negative_edge_decreases (w b x₁ x₂ : ℝ) (hw : w < 0) (hx : x₁ < x₂) :
    affineResponse w b x₂ < affineResponse w b x₁ := by
  unfold affineResponse
  nlinarith [mul_lt_mul_of_neg_left hx hw]

/-- A positive edge preserves the ordering of its input. -/
theorem positive_edge_increases (w b x₁ x₂ : ℝ) (hw : 0 < w) (hx : x₁ < x₂) :
    affineResponse w b x₁ < affineResponse w b x₂ := by
  unfold affineResponse
  nlinarith [mul_lt_mul_of_pos_left hx hw]

/-- Two negative edges compose to an increasing two-step response. -/
theorem two_negative_edges_compose_increasing
    (w₁ w₂ b₁ b₂ x₁ x₂ : ℝ) (hw₁ : w₁ < 0) (hw₂ : w₂ < 0) (hx : x₁ < x₂) :
    affineResponse w₂ b₂ (affineResponse w₁ b₁ x₁) <
      affineResponse w₂ b₂ (affineResponse w₁ b₁ x₂) := by
  have hinner : affineResponse w₁ b₁ x₂ < affineResponse w₁ b₁ x₁ :=
    negative_edge_decreases w₁ b₁ x₁ x₂ hw₁ hx
  exact negative_edge_decreases w₂ b₂ _ _ hw₂ hinner

/-- Mass-action flux for a two-reactant step with positive rate constant and abundances. -/
def massActionFlux (k reactants : ℝ) : ℝ := k * reactants

theorem mass_action_positive_two_reactants
    (k c₁ c₂ : ℝ) (hk : 0 < k) (hc₁ : 0 < c₁) (hc₂ : 0 < c₂) :
    0 < massActionFlux k (c₁ * c₂) := by
  unfold massActionFlux
  positivity

/-- In a contractive affine feedback loop, raising the constant drive raises the steady state. -/
theorem steadyState_monotone_in_drive (a b₁ b₂ : ℝ) (ha : a < 1) (hb : b₁ ≤ b₂) :
    steadyState a b₁ ≤ steadyState a b₂ := by
  unfold steadyState
  have hpos : 0 < 1 - a := by linarith
  exact div_le_div_of_nonneg_right hb (le_of_lt hpos)

end BioLib.PhaseIII
