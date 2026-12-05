---
title: Returns and refunds
version: 1.3
owner: Commerce BA
---

# Returns and refunds: business requirements

Version 1.3, approved for the spring release. This document describes how customers return
items bought on the web store and how money goes back to them.

## 1. Scope

The web store and the mobile app. Marketplace sellers are out of scope for this release.

## 2. Return window

- **BR-1** Customers can return any item within 30 days of delivery.
- **BR-2** Items marked final sale cannot be returned.
- **BR-3** Customers start a return from the order page and receive a prepaid shipping label by email.

## 3. Refunds

- **BR-4** Refunds go back to the original payment method within 10 business days of the warehouse receiving the item.
- **BR-5** Customers may choose store credit instead of a refund, with a 10% bonus on the credit.
- **BR-6** Shipping fees are refunded only when the item arrived damaged or wrong.

## 4. Exchanges

- **BR-7** Customers can exchange an item for a different size or colour of the same product.
- **BR-8** An exchange ships when the return is scanned by the carrier.

## 5. Notifications

- **BR-9** The customer gets an email when the return is received and when the refund is issued.
- **BR-10** Support agents should see the return status in the support console.

## 6. Reporting

- **BR-11** Finance receives a daily export of refunds issued, by payment method.
