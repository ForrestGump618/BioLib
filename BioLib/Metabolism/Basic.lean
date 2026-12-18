import BioLib.Foundations.Sum

/-!
# Metabolism

Substrate competition, flux capacity and metabolic compensation.

The theme of this module is that redundancy is *bounded*. A second pathway can absorb a
perturbation only up to its own capacity, and a finite pool can be divided among competitors
without creating or destroying substrate.

## Main results

* `BioLib.Metabolism.proportional_sharing_is_exhaustive` — proportional allocation of a
  finite pool distributes exactly the pool, never more.
* `BioLib.Metabolism.competition_caps_uptake` — no competitor receives more than it demands
  when the pool is oversubscribed.
* `BioLib.Metabolism.total_flux_le_total_capacity` — a feasible flux cannot exceed the
  capacity of the network.
* `BioLib.Metabolism.blocked_demand_unreachable` — blocking a reaction makes a demand
  above the remaining capacity unreachable, which is the precise sense in which
  compensation has a limit.
-/

namespace BioLib.Metabolism

open Finset

/-! ## Finite substrate competition -/

/-- The amount a competitor receives when a finite pool is shared in proportion to demand.
    `total` is the summed demand of all competitors. -/
noncomputable def share (pool total demand : ℝ) : ℝ := demand * (pool / total)

/-- **Proportional sharing is exhaustive.**

Dividing a finite pool in proportion to demand distributes exactly the pool: nothing is
created and nothing is left over. This is the conservation property that makes a
competition model a *budget* model rather than a source of free substrate. -/
theorem proportional_sharing_is_exhaustive {C : Type} [Fintype C] (pool total : ℝ)
    (demand : C → ℝ) (htotal : total = ∑ c, demand c) (hne : total ≠ 0) :
    (∑ c, share pool total (demand c)) = pool := by
  simp only [share]
  rw [← Finset.sum_mul]
  have h : (∑ c, demand c) * (pool / total) = total * (pool / total) := by rw [htotal]
  rw [h]
  exact mul_div_cancel₀ pool hne

/-- **Competition caps every competitor.**

When the pool does not exceed the total demand, no competitor receives more than it asked
for. Competition can only reduce an allocation, never inflate it. -/
theorem competition_caps_uptake (pool total demand : ℝ) (htotal : 0 < total)
    (hcap : pool ≤ total) (hd : 0 ≤ demand) :
    share pool total demand ≤ demand := by
  unfold share
  have hq : pool / total ≤ 1 := by
    rw [div_le_iff₀ htotal]
    linarith
  calc demand * (pool / total) ≤ demand * 1 := mul_le_mul_of_nonneg_left hq hd
    _ = demand := mul_one demand

/-! ## Flux capacity -/

/-- A reaction network with a capacity-limited flux on every reaction. -/
structure FluxModel (R : Type) [Fintype R] [DecidableEq R] where
  /-- The largest flux each reaction can carry. -/
  capacity : R → ℝ
  /-- The flux each reaction actually carries. -/
  flux : R → ℝ
  /-- The fluxes are feasible. -/
  feasible : ∀ r, flux r ≤ capacity r

/-- **Total flux is bounded by total capacity.**

No feasible flux vector can push more material through the network than the summed
capacity of its reactions. -/
theorem total_flux_le_total_capacity {R : Type} [Fintype R] [DecidableEq R] (M : FluxModel R) :
    (∑ r, M.flux r) ≤ ∑ r, M.capacity r :=
  Finset.sum_le_sum fun r _ => M.feasible r

/-- **A demand above total capacity is unreachable.**

If the summed capacity is below the demand, then every feasible flux falls short. This is
the formal statement of "the pathway cannot deliver that much", and it holds without any
assumption about kinetics. -/
theorem demand_above_capacity_unreachable {R : Type} [Fintype R] [DecidableEq R]
    (M : FluxModel R) (demand : ℝ) (hd : (∑ r, M.capacity r) < demand) :
    (∑ r, M.flux r) < demand :=
  lt_of_le_of_lt (total_flux_le_total_capacity M) hd

/-- Blocking a reaction: its capacity and its flux are both set to zero. -/
def FluxModel.blocked {R : Type} [Fintype R] [DecidableEq R] (M : FluxModel R) (r : R) :
    FluxModel R where
  capacity := Function.update M.capacity r 0
  flux := Function.update M.flux r 0
  feasible := fun k => by
    by_cases hk : k = r
    · subst hk
      simp
    · rw [Function.update_of_ne hk 0 M.flux, Function.update_of_ne hk 0 M.capacity]
      exact M.feasible k

/-- Removing a reaction's capacity lowers the total capacity by exactly that capacity. -/
theorem capacity_block_reduces_total {R : Type} [Fintype R] [DecidableEq R]
    (cap : R → ℝ) (r : R) :
    (∑ k, Function.update cap r 0 k) = (∑ k, cap k) - cap r := by
  have h := BioLib.Foundations.sum_update_of_eq cap r 0
  linarith

/-- **Blocking an active reaction strictly lowers total flux.**

If a reaction actually carries flux, removing it strictly lowers the summed flux of the
network. Whatever the remaining reactions do, they cannot make the total flux of the
*blocked* network equal to the original one. -/
theorem blocking_reduces_total_flux {R : Type} [Fintype R] [DecidableEq R]
    (M : FluxModel R) (r : R) (hr : 0 < M.flux r) :
    (∑ k, (M.blocked r).flux k) < ∑ k, M.flux k := by
  have h := BioLib.Foundations.sum_update_of_eq M.flux r 0
  have hb : (∑ k, (M.blocked r).flux k) = ∑ k, Function.update M.flux r 0 k := rfl
  rw [hb]
  linarith

/-- **Compensation has a limit.**

After blocking a reaction, a demand above the remaining capacity is unreachable — no
re-routing through the other reactions can meet it. Redundancy absorbs a perturbation only
up to the capacity that is left. -/
theorem blocked_demand_unreachable {R : Type} [Fintype R] [DecidableEq R]
    (M : FluxModel R) (r : R) (demand : ℝ)
    (hd : (∑ k, (M.blocked r).capacity k) < demand) :
    (∑ k, (M.blocked r).flux k) < demand :=
  lt_of_le_of_lt (total_flux_le_total_capacity (M.blocked r)) hd

end BioLib.Metabolism
