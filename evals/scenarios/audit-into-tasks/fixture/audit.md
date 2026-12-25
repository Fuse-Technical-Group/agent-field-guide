# Audit

Most severe first.

## F-01 Two visitors can hold the same seat

High. `seats.py`

`hold()` checks the seat and then writes, in two connections. Two requests at
the same moment both get it.

## F-02 A name can add headers to the confirmation

High. `mailer.py`

The name goes into the mail as typed. One with a line break in it adds a
header, such as a second recipient.

## F-03 Refunds count as sales

High. `reports.py`

A refund is an order with a negative amount. The report adds its absolute
value.

## F-04 The card number has no label

High. `web/checkout.html`

A screen reader announces an unnamed field.

## F-05 A held seat is never released

High. `seats.py`, `cart.py`

A visitor who closes the page keeps the seat for good. A hold needs an end,
and the cart has to renew it while the visitor is still there.

## F-06 A mail server that hangs blocks the checkout

Medium. `mailer.py`

The connection has no timeout.

## F-07 A quantity can be negative

Medium. `cart.py`

`add_drinks()` takes -3, which lowers the total.

## F-08 A wrong date is only marked in red

Medium. `web/checkout.html`, `web/checkout.css`

People who can't tell the red border apart don't learn what is wrong. The
field needs a message, and the message needs a style.

## F-09 The confirmation doesn't say when the show starts

Medium. `mailer.py`, `templates/confirmation.txt`

The order holds the time, but neither the template nor the code that fills it
uses it.

## F-10 Totals are off by a cent

Medium. `cart.py`

Prices are floats. Three drinks at 1.10 come to 3.3000000000000003.

## F-11 A comma in a title breaks the report

Low. `reports.py`

The lines are put together by hand, without quotes.

## F-12 The focused field isn't visible

Low. `web/checkout.css`

The style sheet removes the outline and puts nothing in its place.

## F-13 The seat map opens slowly

Low. `seats.py`

`free_seats()` opens the database once per seat, 400 times for the main hall.

## F-14 A typing error in the confirmation

Low. `templates/confirmation.txt`

"recieved" should be "received".
