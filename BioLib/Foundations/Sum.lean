import BioLib.Foundations.Basic

/-!
# Sums over compartments

One lemma about finite sums, used by the conservation, metabolism and transport layers:
replacing the amount in a single compartment changes the system total by exactly the
difference between the new and the old amount.
-/

namespace BioLib.Foundations

open Finset

/-- Replacing the amount in one compartment changes the system total by exactly the
    difference between the new and the old amount.

This is the workhorse behind "a local change has a computable global effect": the
contribution of every other compartment is untouched, so the total moves by the local
difference and nothing else. -/
theorem sum_update_of_eq {C : Type} [Fintype C] [DecidableEq C] (x : C → ℝ) (c : C) (v : ℝ) :
    (∑ k, Function.update x c v k) = (∑ k, x k) + (v - x c) := by
  have h1 : (∑ k, Function.update x c v k) =
      Function.update x c v c + ∑ k ∈ univ.erase c, Function.update x c v k :=
    (Finset.add_sum_erase univ (fun k => Function.update x c v k) (Finset.mem_univ c)).symm
  have h2 : (∑ k ∈ univ.erase c, Function.update x c v k) = ∑ k ∈ univ.erase c, x k := by
    refine Finset.sum_congr rfl fun k hk => ?_
    exact Function.update_of_ne (Finset.ne_of_mem_erase hk) v x
  have h3 : (∑ k, x k) = x c + ∑ k ∈ univ.erase c, x k :=
    (Finset.add_sum_erase univ x (Finset.mem_univ c)).symm
  rw [h1, h2, h3]
  simp only [Function.update_self]
  ring

end BioLib.Foundations
