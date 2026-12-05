---
title: Returns and refunds
version: 2.0
owner: Commerce BA
---

# Returns and refunds: business requirements

Version 2.0, change request CR-42 (return fraud and margin). This document describes how
customers return items bought on the web store and how money goes back to them.

## 1. Scope

The web store and the mobile app. Marketplace sellers are out of scope for this release.

## 2. Return window

- **BR-1** Customers can return any item within 14 days of delivery.
- **BR-2** Items marked final sale cannot be returned.
- **BR-3** Customers start a return from the order page and receive a prepaid shipping label by email.
- **BR-12** Returns of orders over $500 must pass a fraud review before a label is issued.

## 3. Refunds

- **BR-4** Refunds go back to the original payment method within 5 business days of the warehouse receiving the item.
- **BR-6** Shipping fees are refunded only when the item arrived damaged or wrong.
- **BR-13** Partial refunds are allowed when only some items of an order come back, prorated by item price.

## 4. Exchanges

- **BR-7** Customers can exchange an item for a different size or colour of the same product.
- **BR-8** An exchange ships when the return is scanned by the carrier.

## 5. Notifications

- **BR-9** The customer gets an email when the return is received and when the refund is issued.
- **BR-10** Support agents must see the return status and the fraud review outcome in the support console.

## 6. Reporting

- **BR-11** Finance receives a daily export of refunds issued, by payment method.
