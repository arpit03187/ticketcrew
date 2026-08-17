---
id: BUG-1
title: apply_discount returns the discount, not the final price
acceptance:
  - apply_discount(100, 20) == 80
  - apply_discount(50, 0) == 50
  - apply_discount(40, 100) == 0
test_command: python -m pytest -q
---

`pricing.apply_discount(price, percent)` is supposed to return the **price after discount**.
Right now it returns `price * percent/100` (the savings) instead of `price * (1 - percent/100)`.

Keep the existing validation (percent between 0 and 100). Do not change the function signature.
Fix the implementation so `test_pricing.py` passes.
