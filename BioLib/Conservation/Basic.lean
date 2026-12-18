import BioLib.Foundations.Sum

/-!
# Conservation

Mass balance, stoichiometry and compartment accounting.

Nothing here says that a particular biological system is closed. Every theorem states the
accounting identity and the assumption under which it holds; whether a real system
satisfies the assumption is an empirical question that belongs in the evidence layer.

## Main results

* `BioLib.Conservation.closed_system_mass_conservation` — a network whose reactions are all
  mass-balanced cannot change the total amount, whatever the fluxes are.
* `BioLib.Conservation.weighted_total_conserved` — the same statement for a weighted total,
  which is what a conserved moiety is.
* `BioLib.Conservation.openBalance_eq_initial_add_net` — an open compartment accumulates
  exactly its net influx over time.
* `BioLib.Conservation.openBalance_nonneg` — amounts stay nonnegative while influx covers
  efflux.
-/

namespace BioLib.Conservation

open Finset

/-! ## Stoichiometry -/

/-- A stoichiometric network over a finite set of species `S` and reactions `R`. -/
structure StoichNetwork (S R : Type) where
  /-- Stoichiometric coefficient of species `s` in reaction `r`: negative for consumption,
      positive for production. -/
  nu : R → S → ℝ

/-- The change of the total amount is the sum over reactions of (net stoichiometry × flux). -/
theorem StoichNetwork.total_change {S R : Type} [Fintype S] [Fintype R]
    (N : StoichNetwork S R) (v : R → ℝ) :
    (∑ s, ∑ r, N.nu r s * v r) = ∑ r, (∑ s, N.nu r s) * v r := by
  have h : ∀ r, (∑ s, N.nu r s) * v r = ∑ s, N.nu r s * v r :=
    fun r => Finset.sum_mul Finset.univ (N.nu r) (v r)
  simp_rw [h]
  exact Finset.sum_comm

/-- **Closed-system mass conservation.**

If every reaction is mass-balanced — the species it produces and the species it consumes
sum to the same total — then no choice of reaction fluxes can change the total amount.
The fluxes are free; the accounting is not. -/
theorem closed_system_mass_conservation {S R : Type} [Fintype S] [Fintype R]
    (N : StoichNetwork S R) (hbal : ∀ r, ∑ s, N.nu r s = 0) (v : R → ℝ) :
    (∑ s, ∑ r, N.nu r s * v r) = 0 := by
  rw [N.total_change v]
  simp [hbal]

/-- **Stoichiometric conservation of a weighted total.**

A conserved moiety is a linear combination of species that every reaction preserves. If
`w` is such a combination, the weighted total is invariant under any flux vector. Taking
`w = 1` recovers total mass; taking `w` to pick out a chemical group recovers a moiety such
as a phosphate or an amino group. -/
theorem weighted_total_conserved {S R : Type} [Fintype S] [Fintype R]
    (N : StoichNetwork S R) (w : S → ℝ) (hw : ∀ r, ∑ s, w s * N.nu r s = 0) (v : R → ℝ) :
    (∑ s, w s * (∑ r, N.nu r s * v r)) = 0 := by
  have h1 : (∑ s, w s * (∑ r, N.nu r s * v r)) = ∑ s, ∑ r, w s * (N.nu r s * v r) := by
    refine Finset.sum_congr rfl fun s _ => ?_
    rw [Finset.mul_sum]
  have h2 : ∀ r, (∑ s, w s * (N.nu r s * v r)) = (∑ s, w s * N.nu r s) * v r := by
    intro r
    rw [Finset.sum_mul]
    refine Finset.sum_congr rfl fun s _ => ?_
    ring
  rw [h1, Finset.sum_comm]
  simp_rw [h2]
  simp [hw]

/-! ## Open compartments -/

/-- Discrete-time accounting for an open compartment: the amount at step `n + 1` is the
    amount at step `n` plus influx minus efflux. -/
def openBalance (x0 : ℝ) (inflow outflow : ℕ → ℝ) : ℕ → ℝ
  | 0 => x0
  | n + 1 => openBalance x0 inflow outflow n + inflow n - outflow n

/-- **Open-system compartment balance.**

The amount at any step is the initial amount plus the accumulated net influx. This is an
identity, not a model: it holds for every inflow and outflow sequence, and it is what makes
"the compartment gained more than it imported" a checkable statement rather than a
rhetorical one. -/
theorem openBalance_eq_initial_add_net (x0 : ℝ) (inflow outflow : ℕ → ℝ) :
    ∀ n, openBalance x0 inflow outflow n = x0 + ∑ k ∈ Finset.range n, (inflow k - outflow k)
  | 0 => by simp [openBalance]
  | n + 1 => by
      simp only [openBalance]
      rw [openBalance_eq_initial_add_net x0 inflow outflow n,
        Finset.sum_range_succ (fun k => inflow k - outflow k) n]
      ring

/-- **Balanced flux keeps an open compartment constant.**

An open system can still be at steady state: it stays at its initial amount exactly when
influx equals efflux at every step. "Open" does not imply "changing". -/
theorem openBalance_const_of_balanced_flux (x0 : ℝ) (inflow outflow : ℕ → ℝ)
    (hbal : ∀ n, inflow n = outflow n) : ∀ n, openBalance x0 inflow outflow n = x0
  | 0 => rfl
  | n + 1 => by
      simp only [openBalance]
      rw [openBalance_const_of_balanced_flux x0 inflow outflow hbal n, hbal n]
      ring

/-- **Nonnegativity is preserved while influx covers efflux.**

An amount cannot go below zero in this accounting, provided the compartment is never asked
to export more than it imports. This is the formal counterpart of the modelling convention
that a concentration is nonnegative, and it identifies exactly which assumption a negative
prediction would violate. -/
theorem openBalance_nonneg (x0 : ℝ) (inflow outflow : ℕ → ℝ) (hx : 0 ≤ x0)
    (hflux : ∀ n, outflow n ≤ inflow n) : ∀ n, 0 ≤ openBalance x0 inflow outflow n
  | 0 => hx
  | n + 1 => by
      simp only [openBalance]
      have ih := openBalance_nonneg x0 inflow outflow hx hflux n
      have hf := hflux n
      linarith

end BioLib.Conservation
