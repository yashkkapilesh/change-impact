# 6 requirement changes reach 25 of 38 items

![change impact: 25 of 38 items · blast 40](https://img.shields.io/badge/change%20impact-25%20of%2038%20items%20%C2%B7%20blast%2040-orange)

16 direct and 9 likely across 8 stories, 10 tests and 7 endpoints. 7 still quote a value the new version changed.

| | |
|---|---|
| Blast radius | 40 of 100 (wide) |
| Direct / likely / possible | 16 / 9 / 0 |
| Stale values | 7 |
| Changes nothing covers | 0 |

## What changed

| Req | Change | Text | Size | Reach |
|---|---|---|---:|---:|
| BR-1 | Changed (30 days → 14 days) | ~~BR-1 Customers can return any item within 30 days of delivery.~~ → BR-1 Customers can return any item within 14 days of delivery. | 90 | 9 |
| BR-12 | Added (new requirement) | BR-12 Returns of orders over $500 must pass a fraud review before a label is issued. | 70 | 10 |
| BR-5 | Removed (requirement removed) | BR-5 Customers may choose store credit instead of a refund, with a 10% bonus on the credit. | 100 | 4 |
| BR-4 | Changed (10 business days → 5 business days) | ~~BR-4 Refunds go back to the original payment method within 10 business days of the warehouse receiving the item.~~ → BR-4 Refunds go back to the original payment method within 5 business days of the warehouse receiving the item. | 90 | 8 |
| BR-13 | Added (new requirement) | BR-13 Partial refunds are allowed when only some items of an order come back, prorated by item price. | 70 | 2 |
| BR-10 | Changed (wording changed; should → must) | ~~BR-10 Support agents should see the return status in the support console.~~ → BR-10 Support agents must see the return status and the fraud review outcome in the support console. | 80 | 4 |

## What it reaches

| Ring | Impact | Kind | Item | Why |
|---|---:|---|---|---|
| direct | 95 | test | `features/returns.feature:12` Return rejected after the window | cites BR-1 |
| direct | 93 | endpoint | `POST /refunds` Issue a refund to the original payment method **still says 10 business days** | still says 10 business days |
| direct | 93 | test | `features/returns.feature:5` Return accepted inside the 30-day window **still says 30 days** | cites BR-1 |
| direct | 91 | test | `features/refunds.feature:3` Refund to the original card **still says 10 business days** | still says 10 business days |
| direct | 90 | story | `RET-111` Store credit with 10% bonus **still says 10%** | still says 10% |
| direct | 90 | test | `features/refunds.feature:8` Customer chooses store credit **still says 10%** | still says 10% |
| direct | 86 | story | `RET-102` Enforce the 30-day return window **still says 30 days** | still says 30 days |
| direct | 85 | endpoint | `POST /store-credit` Issue store credit with bonus instead of a refund | shares credit, store, instead, bonus (0.71) |
| direct | 81 | story | `RET-110` Refund to original payment method **still says 10 business days** | still says 10 business days |
| direct | 80 | story | `RET-132` Return status in support console | cites BR-10 |
| direct | 71 | endpoint | `GET /returns/{returnId}` Return status | shares status, agents, returns (0.45) |
| direct | 65 | test | `unit/test_refunds.py::test_store_credit_bonus_is_ten_percent` test_store_credit_bonus_is_ten_percent | shares credit, store, bonus (0.39) |
| direct | 64 | test | `unit/support-console.spec.js::shows the return status for an order` shows the return status for an order | tests story RET-132 |
| direct | 54 | endpoint | `POST /orders/{orderId}/returns` Start a return for items in an order | shares orders, returns, window, label (0.28) |
| direct | 54 | story | `RET-130` Return received email | shares receiving, warehouse, returns (0.36) |
| direct | 51 | story | `RET-131` Refund issued email | shares refunds, payment, method (0.23) |
| likely | 48 | endpoint | `POST /returns/{returnId}/label` Issue a prepaid shipping label | shares label, issued, returns (0.41) |
| likely | 39 | test | `unit/test_refunds.py::test_refund_full_order_amount` test_refund_full_order_amount | shares original, refunds, payment, method (0.26) |
| likely | 33 | test | `features/returns.feature:17` Final sale item cannot be returned | shares item, returns, customers (0.22) |
| likely | 33 | test | `unit/test_refunds.py::test_daily_refund_export_groups_by_payment_method` test_daily_refund_export_groups_by_payment_method | shares payment, method, refunds (0.22) |
| likely | 31 | endpoint | `GET /reports/refunds/daily` Daily export of refunds by payment method | shares refunds, payment, method (0.20) |
| likely | 29 | story | `RET-101` Start a return from the order page | shares returns, customers, item (0.19) |
| likely | 28 | story | `RET-103` Email a prepaid return label | shares label, returns (0.24) |
| likely | 26 | endpoint | `GET /orders/{orderId}/returns` List returns for an order | shares orders, returns (0.22) |
| likely | 25 | test | `features/refunds.feature:13` Refund issued email | shares issued, refunds (0.22) |

---

Generated locally by [change-impact](https://github.com/yashkkapilesh/change-impact), part of the PM tools family. Deterministic: same documents, same map.
