@returns
Feature: Return an item

  @BR-1
  Scenario: Return accepted inside the 30-day window
    Given an order delivered 29 days ago
    When the customer starts a return for one item
    Then the return is accepted
    And a prepaid label is emailed

  @BR-1
  Scenario: Return rejected after the window
    Given an order delivered 31 days ago
    When the customer starts a return
    Then the customer sees that the return window has closed

  Scenario: Final sale item cannot be returned
    Given an item marked final sale
    When the customer opens the return form
    Then the item is not selectable

  Scenario: Exchange for a different size
    Given a delivered order with a medium shirt
    When the customer asks to exchange it for a large
    Then a return label is emailed
    And the large ships when the carrier scans the parcel
