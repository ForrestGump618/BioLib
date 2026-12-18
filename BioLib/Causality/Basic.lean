import BioLib.Foundations.Basic

/-!
# Causal models, interventions and mediation

BioLib models causality in the *interventional response function* style. A model is a
function giving the value of every node under every hard intervention, subject to the two
structural laws that any such system obeys:

* `hard` — a clamped node takes the clamped value;
* `cons` — clamping a node to the value it already takes changes nothing (composition).

Mediation, direct and indirect effects, clamping and compensation are then *derived* from
those two laws, so a theorem about `CausalModel` is a theorem about every causal model of
this shape, not about one biological system.

Empirical content enters only through explicit hypotheses such as `FullyMediates` and
`NoEffectOn`. A proof of `full_mediation_direct_effect_zero` says: *if* the mediator
really carries the whole effect, *then* the direct effect vanishes. It does not say that
any particular mediator in any particular organism does so.
-/

namespace BioLib.Causality

/-- A hard intervention over the nodes `V`. `some a` clamps a node to `a`; `none` leaves
    the node free to follow its own mechanism. -/
abbrev NodeIntervention (V : Type) := V → Option ℝ

/-- Clamp node `x` to `a`, overriding any earlier assignment to `x`. -/
def clamp {V : Type} [DecidableEq V] (ρ : NodeIntervention V) (x : V) (a : ℝ) :
    NodeIntervention V :=
  Function.update ρ x (some a)

@[simp] theorem clamp_self {V : Type} [DecidableEq V] (ρ : NodeIntervention V) (x : V) (a : ℝ) :
    clamp ρ x a x = some a := by
  simp [clamp]

theorem clamp_of_ne {V : Type} [DecidableEq V] (ρ : NodeIntervention V) (x y : V) (a : ℝ)
    (h : y ≠ x) : clamp ρ x a y = ρ y := by
  simp [clamp, h]

/-- The observational regime: no node is clamped. -/
def free {V : Type} : NodeIntervention V := fun _ => none

@[simp] theorem free_apply {V : Type} (v : V) : free v = none := rfl

/-- A causal model over nodes `V`. -/
structure CausalModel (V : Type) [DecidableEq V] where
  /-- Value of every node under every intervention. -/
  val : NodeIntervention V → V → ℝ
  /-- Hard interventions are effective: a clamped node takes the clamped value. -/
  hard : ∀ (ρ : NodeIntervention V) (x : V) (a : ℝ),
    val (Function.update ρ x (some a)) x = a
  /-- Composition: clamping a node to the value it already takes changes nothing. -/
  cons : ∀ (ρ : NodeIntervention V) (x v : V),
    val (Function.update ρ x (some (val ρ x))) v = val ρ v

/-- Clamping a node to the value it already takes leaves the world unchanged. -/
theorem CausalModel.val_clamp_self {V : Type} [DecidableEq V] (M : CausalModel V)
    (ρ : NodeIntervention V) (x v : V) :
    M.val (clamp ρ x (M.val ρ x)) v = M.val ρ v :=
  M.cons ρ x v

/-- A clamped node takes the clamped value. -/
theorem CausalModel.val_clamp {V : Type} [DecidableEq V] (M : CausalModel V)
    (ρ : NodeIntervention V) (x : V) (a : ℝ) :
    M.val (clamp ρ x a) x = a :=
  M.hard ρ x a

/-- Total effect of moving `x` from `a` to `b` on `y`, from the observational regime. -/
def CausalModel.totalEffect {V : Type} [DecidableEq V] (M : CausalModel V)
    (x y : V) (a b : ℝ) : ℝ :=
  M.val (clamp free x b) y - M.val (clamp free x a) y

/-- Natural direct effect of `x` on `y` not through `m`: `x` moves to `b` while `m` is held
    at the value it would take under `x = a`. -/
def CausalModel.naturalDirectEffect {V : Type} [DecidableEq V] (M : CausalModel V)
    (x m y : V) (a b : ℝ) : ℝ :=
  M.val (clamp (clamp free x b) m (M.val (clamp free x a) m)) y - M.val (clamp free x a) y

/-- Natural indirect effect of `x` on `y` through `m`: the mediator moves from its value
    under `x = a` to its value under `x = b`, while `x` is held at `b`. -/
def CausalModel.naturalIndirectEffect {V : Type} [DecidableEq V] (M : CausalModel V)
    (x m y : V) (a b : ℝ) : ℝ :=
  M.val (clamp (clamp free x b) m (M.val (clamp free x b) m)) y -
    M.val (clamp (clamp free x b) m (M.val (clamp free x a) m)) y

/-- **Total effect decomposes into direct and indirect effect.**

This holds in every causal model, because it follows from the composition law alone.
It is the formal content of "the effect of an intervention is the sum of the part that
bypasses the mediator and the part that runs through it". -/
theorem CausalModel.totalEffect_eq_direct_add_indirect {V : Type} [DecidableEq V]
    (M : CausalModel V) (x m y : V) (a b : ℝ) :
    M.totalEffect x y a b = M.naturalDirectEffect x m y a b + M.naturalIndirectEffect x m y a b := by
  unfold CausalModel.totalEffect CausalModel.naturalDirectEffect CausalModel.naturalIndirectEffect
  rw [M.val_clamp_self (clamp free x b) m y]
  ring

/-- `m` fully mediates the effect of `x` on `y`: whenever `m` is clamped to a common value,
    `y` no longer depends on what is done to `x`. -/
def CausalModel.FullyMediates {V : Type} [DecidableEq V] (M : CausalModel V) (x m y : V) : Prop :=
  ∀ (ρ ρ' : NodeIntervention V) (c : ℝ),
    ρ m = some c → ρ' m = some c →
    (∀ v, v ≠ x → ρ v = ρ' v) →
    M.val ρ y = M.val ρ' y

/-- **Full mediation kills the direct effect.**

If the mediator carries the whole effect, the natural direct effect vanishes for every
pair of treatment levels. -/
theorem CausalModel.full_mediation_direct_effect_zero {V : Type} [DecidableEq V]
    (M : CausalModel V) (x m y : V) (h : M.FullyMediates x m y) (a b : ℝ) :
    M.naturalDirectEffect x m y a b = 0 := by
  unfold CausalModel.naturalDirectEffect
  set c := M.val (clamp free x a) m
  have hrewrite : M.val (clamp free x a) y = M.val (clamp (clamp free x a) m c) y :=
    (M.val_clamp_self (clamp free x a) m y).symm
  rw [hrewrite]
  have h1 : clamp (clamp free x b) m c m = some c := clamp_self _ _ _
  have h2 : clamp (clamp free x a) m c m = some c := clamp_self _ _ _
  have hagree : ∀ v, v ≠ x → clamp (clamp free x b) m c v = clamp (clamp free x a) m c v := by
    intro v hv
    by_cases hvm : v = m
    · subst hvm
      rw [clamp_self, clamp_self]
    · rw [clamp_of_ne _ _ _ _ hvm, clamp_of_ne _ _ _ _ hvm,
          clamp_of_ne _ _ _ _ hv, clamp_of_ne _ _ _ _ hv]
  have heq := h (clamp (clamp free x b) m c) (clamp (clamp free x a) m c) c h1 h2 hagree
  linarith

/-- **Clamping the mediator blocks the effect of the treatment.**

Under full mediation, holding `m` at a fixed value makes `y` independent of `x`. This is
the formal statement behind "blocking the downstream node abolishes the upstream effect"
— and it is conditional on full mediation holding. -/
theorem CausalModel.mediator_clamp_blocks_effect {V : Type} [DecidableEq V]
    (M : CausalModel V) (x m y : V) (h : M.FullyMediates x m y) (c a b : ℝ) :
    M.val (clamp (clamp free x b) m c) y = M.val (clamp (clamp free x a) m c) y := by
  have h1 : clamp (clamp free x b) m c m = some c := clamp_self _ _ _
  have h2 : clamp (clamp free x a) m c m = some c := clamp_self _ _ _
  have hagree : ∀ v, v ≠ x → clamp (clamp free x b) m c v = clamp (clamp free x a) m c v := by
    intro v hv
    by_cases hvm : v = m
    · subst hvm
      rw [clamp_self, clamp_self]
    · rw [clamp_of_ne _ _ _ _ hvm, clamp_of_ne _ _ _ _ hvm,
          clamp_of_ne _ _ _ _ hv, clamp_of_ne _ _ _ _ hv]
  exact h _ _ c h1 h2 hagree

/-- Under full mediation the total effect *is* the indirect effect. -/
theorem CausalModel.full_mediation_total_eq_indirect {V : Type} [DecidableEq V]
    (M : CausalModel V) (x m y : V) (h : M.FullyMediates x m y) (a b : ℝ) :
    M.totalEffect x y a b = M.naturalIndirectEffect x m y a b := by
  rw [M.totalEffect_eq_direct_add_indirect x m y a b,
      M.full_mediation_direct_effect_zero x m y h a b]
  ring

/-- `x` has no effect on `m`: the value of `m` does not depend on what is done to `x`. -/
def CausalModel.NoEffectOn {V : Type} [DecidableEq V] (M : CausalModel V) (x m : V) : Prop :=
  ∀ (ρ ρ' : NodeIntervention V), (∀ v, v ≠ x → ρ v = ρ' v) → M.val ρ m = M.val ρ' m

/-- **No effect on the mediator means no indirect effect.**

If the treatment does not move the mediator, the mediated path carries nothing. -/
theorem CausalModel.no_effect_on_mediator_indirect_effect_zero {V : Type} [DecidableEq V]
    (M : CausalModel V) (x m y : V) (h : M.NoEffectOn x m) (a b : ℝ) :
    M.naturalIndirectEffect x m y a b = 0 := by
  have h1 : M.val (clamp (clamp free x b) m (M.val (clamp free x b) m)) y
      = M.val (clamp free x b) y :=
    M.val_clamp_self (clamp free x b) m y
  have hm : M.val (clamp free x a) m = M.val (clamp free x b) m := by
    apply h
    intro v hv
    rw [clamp_of_ne _ _ _ _ hv, clamp_of_ne _ _ _ _ hv]
  calc M.naturalIndirectEffect x m y a b
      = M.val (clamp (clamp free x b) m (M.val (clamp free x b) m)) y -
          M.val (clamp (clamp free x b) m (M.val (clamp free x a) m)) y := rfl
    _ = M.val (clamp free x b) y -
          M.val (clamp (clamp free x b) m (M.val (clamp free x a) m)) y := by rw [h1]
    _ = M.val (clamp free x b) y -
          M.val (clamp (clamp free x b) m (M.val (clamp free x b) m)) y := by rw [hm]
    _ = 0 := by rw [h1]; ring

/-! ## Building models -/

/-- Value of a node in a world assembled from a "free value" function: a clamped node
    takes the clamped value, an unclamped node follows `f`. -/
def mkVal {V : Type} (f : NodeIntervention V → V → ℝ) (ρ : NodeIntervention V) (v : V) : ℝ :=
  match ρ v with
  | some a => a
  | none => f ρ v

theorem mkVal_hard {V : Type} [DecidableEq V] (f : NodeIntervention V → V → ℝ)
    (ρ : NodeIntervention V) (x : V) (a : ℝ) :
    mkVal f (Function.update ρ x (some a)) x = a := by
  simp [mkVal, Function.update_self]

theorem mkVal_congr {V : Type} (f : NodeIntervention V → V → ℝ)
    (ρ ρ' : NodeIntervention V) (v : V)
    (hval : ρ v = ρ' v) (hfree : f ρ v = f ρ' v) :
    mkVal f ρ v = mkVal f ρ' v := by
  unfold mkVal
  rw [hval, hfree]

theorem mkVal_cons {V : Type} [DecidableEq V] (f : NodeIntervention V → V → ℝ)
    (ρ : NodeIntervention V) (x v : V)
    (hinv : ∀ (ρ' : NodeIntervention V) (x' v' : V), v' ≠ x' →
      f (Function.update ρ' x' (some (mkVal f ρ' x'))) v' = f ρ' v') :
    mkVal f (Function.update ρ x (some (mkVal f ρ x))) v = mkVal f ρ v := by
  by_cases hxv : v = x
  · subst hxv
    simp [mkVal, Function.update_self]
  · exact mkVal_congr f _ _ v
      (Function.update_of_ne hxv (some (mkVal f ρ x)) ρ)
      (hinv ρ x v hxv)

/-- Build a causal model from a free-value function, provided the function is invariant
    under clamping a node to the value it already takes. -/
def CausalModel.ofFree {V : Type} [DecidableEq V] (f : NodeIntervention V → V → ℝ)
    (hinv : ∀ (ρ : NodeIntervention V) (x v : V), v ≠ x →
      f (Function.update ρ x (some (mkVal f ρ x))) v = f ρ v) : CausalModel V :=
  { val := mkVal f
    hard := mkVal_hard f
    cons := fun ρ x v => mkVal_cons f ρ x v hinv }

/-- Reading a node through a default: the clamped value if any, the default otherwise. -/
theorem getD_update_ne {V : Type} [DecidableEq V] (ρ : NodeIntervention V) (x u : V)
    (a d : ℝ) (h : u ≠ x) :
    (Function.update ρ x (some a) u).getD d = (ρ u).getD d := by
  simp [Function.update_of_ne h]

theorem getD_update_self {V : Type} [DecidableEq V] (ρ : NodeIntervention V) (x : V)
    (a d : ℝ) :
    (Function.update ρ x (some a) x).getD d = a := by
  simp [Function.update_self]

end BioLib.Causality
