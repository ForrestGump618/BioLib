import BioLib.Foundations.Basic

/-!
# Dynamics

Time evolution, feedback, steady states and state transitions, in the simplest setting that
still supports the arguments one actually makes in biology: a scalar discrete-time affine
system `x₍ₙ₊₁₎ = a · xₙ + b`.

`a` is the feedback gain. `a < 1` is a negative-feedback (self-limiting) loop, `a > 1` is a
positive-feedback (amplifying) loop, and `b` is the external drive — a dose, a nutrient
supply, a stimulus.

The point of the module is that every stability or amplification claim is *conditional on
the gain*. There is no theorem here of the form "negative feedback is stable"; there are
theorems of the form "if `0 ≤ a < 1`, then …".

## Main results

* `BioLib.Dynamics.steadyState_exists`, `BioLib.Dynamics.steadyState_unique` — a steady
  state exists and is unique as soon as the gain is not exactly one.
* `BioLib.Dynamics.affineTraj_eq` — the exact trajectory, which makes every later statement
  a one-line corollary.
* `BioLib.Dynamics.contraction_to_steadyState` — negative feedback shrinks the distance to
  the steady state.
* `BioLib.Dynamics.amplification_away_from_steadyState` — positive feedback grows it.
* `BioLib.Dynamics.threshold_preserved` — a self-limiting loop never overshoots its steady
  state, so "below threshold" is a persistent state.
* `BioLib.Dynamics.monotone_in_input` — a larger drive never yields a lower state when the
  gain is nonnegative.
-/

namespace BioLib.Dynamics

/-- Discrete-time affine dynamics: `x₍ₙ₊₁₎ = a · xₙ + b`. -/
def affineTraj (a b x0 : ℝ) : ℕ → ℝ
  | 0 => x0
  | n + 1 => a * affineTraj a b x0 n + b

/-- The candidate steady state `b / (1 - a)` of the affine system. -/
noncomputable def steadyState (a b : ℝ) : ℝ := b / (1 - a)

/-- The candidate steady state really is a fixed point of the update. -/
theorem steadyState_fixed (a b : ℝ) (ha : a ≠ 1) :
    a * steadyState a b + b = steadyState a b := by
  unfold steadyState
  have h1 : 1 - a ≠ 0 := sub_ne_zero.mpr ha.symm
  field_simp [h1]
  ring

/-- **Steady-state existence.**

Whenever the gain is not exactly one, the system has a steady state. The hypothesis is
exactly the degenerate case: at `a = 1` the update is a translation, and a translation has
no fixed point unless `b = 0`. -/
theorem steadyState_exists (a b : ℝ) (ha : a ≠ 1) : ∃ x : ℝ, a * x + b = x :=
  ⟨steadyState a b, steadyState_fixed a b ha⟩

/-- **Steady-state uniqueness.**

The steady state is unique as soon as it exists: two fixed points of the same affine update
must coincide. -/
theorem steadyState_unique (a b x y : ℝ) (hx : a * x + b = x) (hy : a * y + b = y)
    (ha : a ≠ 1) : x = y := by
  have h1 : 1 - a ≠ 0 := sub_ne_zero.mpr ha.symm
  have hxy : (1 - a) * (x - y) = 0 := by linarith
  rcases mul_eq_zero.mp hxy with h | h
  · exact absurd h h1
  · linarith

/-- **Exact trajectory.**

The state at step `n` is the steady state plus the initial deviation attenuated by `aⁿ`.
Every qualitative statement in this file is a corollary of this closed form. -/
theorem affineTraj_eq (a b x0 : ℝ) (ha : a ≠ 1) (n : ℕ) :
    affineTraj a b x0 n = a ^ n * (x0 - steadyState a b) + steadyState a b := by
  induction n with
  | zero =>
      simp only [affineTraj, pow_zero]
      ring
  | succ n ih =>
      simp only [affineTraj, ih, pow_succ]
      have h := steadyState_fixed a b ha
      calc a * (a ^ n * (x0 - steadyState a b) + steadyState a b) + b
          = a * (a ^ n * (x0 - steadyState a b)) + (a * steadyState a b + b) := by ring
        _ = a * (a ^ n * (x0 - steadyState a b)) + steadyState a b := by rw [h]
        _ = a ^ n * a * (x0 - steadyState a b) + steadyState a b := by ring

/-- **State persistence at a fixed point.**

A state that sits exactly at a fixed point stays there forever. This is the formal content
of "the system is already at its attractor", and it is what distinguishes a genuinely
persistent state from a merely slow one. -/
theorem fixedPoint_persists (a b c : ℝ) (hc : a * c + b = c) : ∀ n, affineTraj a b c n = c
  | 0 => rfl
  | n + 1 => by
      simp only [affineTraj, fixedPoint_persists a b c hc n, hc]

/-- **A constant trajectory must be a fixed point.**

Conversely, if a trajectory never moves, its initial value is a fixed point of the update.
Together with `fixedPoint_persists` this characterises persistent states exactly. -/
theorem constant_trajectory_is_fixedPoint (a b x0 : ℝ)
    (h : ∀ n, affineTraj a b x0 n = x0) : a * x0 + b = x0 := by
  have h1 : affineTraj a b x0 1 = x0 := h 1
  simpa [affineTraj] using h1

/-- **Negative-feedback stability.**

If the gain is nonnegative and below one, the distance to the steady state never increases:
the loop contracts. "Negative feedback stabilises" is true only under this hypothesis, which
is why the hypothesis is part of the theorem. -/
theorem contraction_to_steadyState (a b x0 : ℝ) (ha : a ≠ 1) (h0 : 0 ≤ a) (h1 : a < 1)
    (n : ℕ) :
    |affineTraj a b x0 (n + 1) - steadyState a b| ≤
      |affineTraj a b x0 n - steadyState a b| := by
  have hpow : a ^ (n + 1) ≤ a ^ n := by
    rw [pow_succ]
    calc a ^ n * a ≤ a ^ n * 1 := mul_le_mul_of_nonneg_left (le_of_lt h1) (pow_nonneg h0 n)
      _ = a ^ n := mul_one _
  have hstep : affineTraj a b x0 (n + 1) - steadyState a b =
      a ^ (n + 1) * (x0 - steadyState a b) := by
    rw [affineTraj_eq a b x0 ha (n + 1)]
    ring
  have hprev : affineTraj a b x0 n - steadyState a b = a ^ n * (x0 - steadyState a b) := by
    rw [affineTraj_eq a b x0 ha n]
    ring
  rw [hstep, hprev, abs_mul, abs_mul, abs_of_nonneg (pow_nonneg h0 _), abs_of_nonneg (pow_nonneg h0 _)]
  exact mul_le_mul_of_nonneg_right hpow (abs_nonneg _)

/-- **Positive-feedback amplification.**

If the gain exceeds one, the distance to the steady state never decreases: the loop
amplifies deviations. Note that the same steady state still exists — a positive-feedback
system has a fixed point, it is simply repelling. -/
theorem amplification_away_from_steadyState (a b x0 : ℝ) (ha : a ≠ 1) (h1 : 1 < a) (n : ℕ) :
    |affineTraj a b x0 n - steadyState a b| ≤
      |affineTraj a b x0 (n + 1) - steadyState a b| := by
  have ha0 : 0 ≤ a := by linarith
  have hpow : a ^ n ≤ a ^ (n + 1) := by
    rw [pow_succ]
    calc a ^ n = a ^ n * 1 := (mul_one _).symm
      _ ≤ a ^ n * a := mul_le_mul_of_nonneg_left (le_of_lt h1) (pow_nonneg ha0 n)
  have hstep : affineTraj a b x0 (n + 1) - steadyState a b =
      a ^ (n + 1) * (x0 - steadyState a b) := by
    rw [affineTraj_eq a b x0 ha (n + 1)]
    ring
  have hprev : affineTraj a b x0 n - steadyState a b = a ^ n * (x0 - steadyState a b) := by
    rw [affineTraj_eq a b x0 ha n]
    ring
  rw [hstep, hprev, abs_mul, abs_mul, abs_of_nonneg (pow_nonneg ha0 _),
    abs_of_nonneg (pow_nonneg ha0 _)]
  exact mul_le_mul_of_nonneg_right hpow (abs_nonneg _)

/-- **No overshoot below the threshold.**

A trajectory that starts below its steady state stays below it for all time, for *any*
nonnegative gain — including an amplifying one. This is the state-persistence statement one
needs for "an early window of availability commits the cell to a state": the trajectory
cannot cross back on its own.

Note what the theorem does not say. It does not say the trajectory converges; with `a > 1`
it diverges away from the threshold while staying on the same side of it. Crossing requires
a negative gain or a change of `b`. -/
theorem threshold_preserved (a b x0 : ℝ) (ha : a ≠ 1) (h0 : 0 ≤ a) (n : ℕ)
    (hbelow : x0 ≤ steadyState a b) :
    affineTraj a b x0 n ≤ steadyState a b := by
  rw [affineTraj_eq a b x0 ha n]
  have hd : x0 - steadyState a b ≤ 0 := by linarith
  have hp : 0 ≤ a ^ n := pow_nonneg h0 n
  have hmul : a ^ n * (x0 - steadyState a b) ≤ 0 := mul_nonpos_of_nonneg_of_nonpos hp hd
  linarith

/-- **No overshoot above the threshold.**

Symmetrically, a trajectory that starts above its steady state stays above it, again for any
nonnegative gain. -/
theorem threshold_preserved_above (a b x0 : ℝ) (ha : a ≠ 1) (h0 : 0 ≤ a) (n : ℕ)
    (habove : steadyState a b ≤ x0) :
    steadyState a b ≤ affineTraj a b x0 n := by
  rw [affineTraj_eq a b x0 ha n]
  have hd : 0 ≤ x0 - steadyState a b := by linarith
  have hp : 0 ≤ a ^ n := pow_nonneg h0 n
  have hmul : 0 ≤ a ^ n * (x0 - steadyState a b) := mul_nonneg hp hd
  linarith

/-- **Conditional monotonic intervention.**

With a nonnegative gain, increasing the drive never lowers the state at any later step: the
response to a larger dose is at least the response to a smaller one. The hypothesis
`0 ≤ a` is essential — a negative gain flips the comparison. -/
theorem monotone_in_input (a : ℝ) (ha : 0 ≤ a) (b₁ b₂ x0 : ℝ) (hb : b₁ ≤ b₂) :
    ∀ n, affineTraj a b₁ x0 n ≤ affineTraj a b₂ x0 n
  | 0 => le_rfl
  | n + 1 => by
      simp only [affineTraj]
      have ih := monotone_in_input a ha b₁ b₂ x0 hb n
      exact add_le_add (mul_le_mul_of_nonneg_left ih ha) hb

end BioLib.Dynamics
