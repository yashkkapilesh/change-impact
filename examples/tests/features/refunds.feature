Feature: Refunds

  Scenario: Refund to the original card
    Given the warehouse received the returned item
    Then the refund is sent to the original payment method
    And it arrives within 10 business days

  Scenario: Customer chooses store credit
    Given a return is approved
    When the customer picks store credit
    Then the credit balance includes a 10% bonus

  Scenario: Refund issued email
    When the refund is issued
    Then the customer gets an email with the amount
