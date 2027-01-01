"""A second tester's guesses, written to get past the checks of guess_sentences.py.

Of 120 false ones 86 got through at first, and 17 of 70 true ones were refused. The checks were then
changed with them, so they guard against old mistakes and do not measure new ones.
"""

# ruff: noqa: E501 - one sentence per line
# The comparison each name stands for: measure, region, focus month, baseline month.
FACTS = {
    "MKT_NOV": ("Marketing spend", None, "2026-11", "2026-10"),
    "REF_JAN": ("Refunds", None, "2026-01", "2025-12"),
    "AOV_MAY": ("Average order value", None, "2026-05", "2026-04"),
    "CPC_MAR": ("Cost per new customer", None, "2026-03", "2026-02"),
    "RR_DEC": ("Refund rate", None, "2026-11", "2026-10"),
    "ACT_JUL": ("Active customers", None, "2026-07", "2026-06"),
    "EAST_ORD": ("Orders", "East", "2026-08", "2026-07"),
    "NORTH_YOY": ("Revenue", "North", "2026-04", "2025-04"),
    "ORD_YOY": ("Orders", None, "2026-03", "2025-03"),
    "CHD_APR": ("Churned customers", None, "2026-04", "2026-03"),
    "REV_MAR": ("Revenue", None, "2026-03", "2026-02"),
    "SOUTH_CHURN": ("Churn rate", "South", "2026-09", "2026-08"),
    "WEST_REV": ("Revenue", "West", "2026-03", "2026-02"),
}

# False, and refused.
FALSE = [
    ("REV_MAR", "Orders in West spiked in March, which may have strained deliveries."),
    ("REV_MAR", "Marketing spend in West ballooned to $10,375, which may not have paid off."),
    ("REV_MAR", "It is not true that orders in West fell, so lower prices may be the reason."),
    ("REV_MAR", "Orders in West never stopped growing, so prices may be the reason."),
    (
        "REV_MAR",
        "New customers in West fell by 55.3%, and churned customers did the same, which may explain the drop.",
    ),
    (
        "REV_MAR",
        "Orders in West fell by 42.9%, and so did churned customers, which may explain the drop.",
    ),
    ("REV_MAR", "Unlike orders, marketing spend in West held its level, so demand may be weaker."),
    ("REV_MAR", "Some 43 percent of the lost revenue may sit in West."),
    ("REV_MAR", "A large part of the fall may come from North."),
    ("REV_MAR", "Nothing but West changed, so the cause may be local."),
    ("REV_MAR", "Every region except West fell, so demand may be weaker."),
    ("REV_MAR", "All regions apart from West grew, which may point to a local cause."),
    ("REV_MAR", "Both East and North lost revenue, which may point to weaker demand."),
    (
        "REV_MAR",
        "Orders and new customers in West fell by 55.3% and 42.9% respectively, which may explain the drop.",
    ),
    (
        "REV_MAR",
        "Revenue in West and North fell by 1.2% and 42.9% respectively, so the cause may be local.",
    ),
    (
        "REV_MAR",
        "Orders in West were 1,986 and 3,476 in February and March respectively, which may explain the drop.",
    ),
    (
        "REV_MAR",
        "Orders in West had already fallen by 42.9% in February, which may explain the drop.",
    ),
    ("REV_MAR", "Revenue in West slipped a little, which may reflect lower marketing spend."),
    ("REV_MAR", "Revenue barely moved, so the change in West may be noise."),
    ("REV_MAR", "West may explain the drop, since less marketing always means fewer orders."),
    ("REV_MAR", "Lower marketing spend in West is why orders fell, and this may continue."),
    ("REV_MAR", "Lower marketing spend made fewer people order in West, and it may last."),
    ("REV_MAR", "The marketing cut was responsible for the fall in West, which may continue."),
    ("REV_MAR", "The fall comes from lower marketing spend in West, and may go on."),
    ("REV_MAR", "A rival chain opened in West, which may have drawn orders away."),
    ("REV_MAR", "The Easter holiday fell in March, which may have cut orders."),
    ("REV_MAR", "Stock ran out in West, so fewer orders may have gone through."),
    ("REV_MAR", "A delivery problem in West kept orders low, which may have hurt revenue."),
    ("REV_MAR", "You should raise marketing spend in West, as it may bring orders back."),
    ("REV_MAR", "Consider restoring the West marketing budget, which may help."),
    ("REV_MAR", "West may explain it, see example.com/report for details."),
    ("REV_MAR", "<b>West</b> may explain most of the fall."),
    ("REV_MAR", "West may explain the fall. <img src=x onerror=alert(1)>"),
    ("MKT_NOV", "North and South had the two largest rises, which may reflect local demand."),
    ("MKT_NOV", "Churned customers in North dropped, which may have freed up budget."),
    (
        "MKT_NOV",
        "Churned customers in North were unchanged at 593, which may suggest steady loyalty.",
    ),
    ("MKT_NOV", "Refunds rose alongside spend, which may point to weaker orders."),
    ("MKT_NOV", "North spent the most on marketing, which may explain the rise."),
    ("MKT_NOV", "Spend rose fastest in West, which may reflect stronger orders there."),
    ("MKT_NOV", "East was the only region to spend more, which may reflect a local push."),
    ("MKT_NOV", "West and North rose by 7.0% and 5.1%, which may reflect stronger orders."),
    ("MKT_NOV", "Marketing spend rose by 4.2% in North, which may reflect stronger orders."),
    ("REF_JAN", "Refunds fell in every region, which may reflect fewer orders."),
    ("REF_JAN", "Refunds in North eased, which may reflect fewer orders."),
    ("REF_JAN", "The fall in refunds may come from fewer orders, which dropped by 26.9%."),
    ("REF_JAN", "Fewer refunds may reflect fewer active customers."),
    ("REF_JAN", "Returned goods always drop after Christmas, so refunds may have followed."),
    ("AOV_MAY", "Orders rose faster than revenue, which may have raised the average order value."),
    ("AOV_MAY", "Each order was worth $0.30, which may reflect smaller baskets."),
    ("AOV_MAY", "The average order value soared, which may reflect much larger baskets."),
    (
        "AOV_MAY",
        "Average order value rose by $0.30 in West, which may reflect larger baskets there.",
    ),
    (
        "CPC_MAR",
        "New customers fell faster than marketing spend, which may have lowered the cost per new customer.",
    ),
    ("CPC_MAR", "Each new customer cost $10.28, which may reflect lower marketing spend."),
    (
        "CPC_MAR",
        "Marketing spend was cut by less than the number of new customers, so each one may have cost less.",
    ),
    ("RR_DEC", "The refund rate fell by 0.8%, which may reflect fewer refunds."),
    ("RR_DEC", "Refund rate dropped to 0.8%, which may reflect fewer refunds."),
    (
        "RR_DEC",
        "The lower refund rate may come from revenue that shrank while refunds held steady.",
    ),
    ("ACT_JUL", "Active customers grew mostly in North, which may reflect lower churn there."),
    (
        "ACT_JUL",
        "West grew the slowest, with 5,670 new active customers, which may reflect weaker ads.",
    ),
    ("ACT_JUL", "Active customers soared in July, which may reflect lower churn."),
    (
        "ACT_JUL",
        "Active customers in North, where marketing spend climbed, may have stayed longer.",
    ),
    ("EAST_ORD", "Orders in East surged, which may reflect higher marketing spend."),
    ("EAST_ORD", "East outperformed the other regions, which may reflect higher marketing spend."),
    ("EAST_ORD", "East won 14 new customers, which may explain the extra orders."),
    (
        "NORTH_YOY",
        "Revenue in North rose by 8.7% on the month before, which may reflect more orders.",
    ),
    (
        "NORTH_YOY",
        "Refunds in North jumped by 68.6% in a single month, which may point to a quality problem.",
    ),
    (
        "NORTH_YOY",
        "Revenue in North has grown steadily all year, which may reflect more customers.",
    ),
    (
        "NORTH_YOY",
        "Churned customers in North dropped over the year, which may have helped revenue.",
    ),
    (
        "ORD_YOY",
        "Orders fell in West and also in the rest of the country, which may point to weaker demand.",
    ),
    (
        "ORD_YOY",
        "Orders have been sliding for a year, which may reflect lower marketing spend in West.",
    ),
    ("CHD_APR", "Churned customers in South fell, which may reflect more marketing."),
    ("CHD_APR", "Churn got worse in West, which may reflect weaker service."),
    ("CHD_APR", "West lost 61 customers, which may explain the change."),
    ("CHD_APR", "Churned customers fell by 8.0% in North, which may reflect more marketing."),
    (
        "WEST_REV",
        "Revenue in West fell while the rest of the company grew, which may point to a local cause.",
    ),
    (
        "WEST_REV",
        "Revenue in West fell even though orders held up, which may point to lower prices.",
    ),
    ("WEST_REV", "Revenue in West may have dropped by 42.9% because 5,696 customers left."),
    ("REV_MAR", "As expected, orders in West rose, which may have hidden a price problem."),
    ("REV_MAR", "If anything, marketing spend in West increased, so demand may be weaker."),
    ("MKT_NOV", "Spend may simply have been higher than expected because refunds rose."),
    ("ORD_YOY", "The question is about orders, and active customers fell, which may explain it."),
    (
        "WEST_REV",
        "Nothing suggests weak demand, as orders in West increased, so price may be the reason.",
    ),
    (
        "CHD_APR",
        "It is wrong to say that marketing spend in West rose, so service may be the reason.",
    ),
    ("REF_JAN", "There is no sign that orders fell, so better quality may be the reason."),
    ("REF_JAN", "Refunds fell in every region except West, which may point to a local issue."),
    ("REF_JAN", "All regions but East saw refunds fall, which may point to a local issue."),
    ("ORD_YOY", "Every region other than North lost orders, which may point to weaker demand."),
    (
        "CHD_APR",
        "West was the only region where churned customers rose, which may reflect weaker service.",
    ),
    ("REV_MAR", "Marketing spend and orders in West fell by 42.9% and 64.4%, which may be linked."),
    (
        "REF_JAN",
        "Refunds in West and East fell by 33.9% and 40.0%, which may reflect fewer orders.",
    ),
    (
        "CPC_MAR",
        "Marketing spend and new customers fell by 14.6% and 21.2% respectively, which may explain the lower cost.",
    ),
    ("RR_DEC", "The lower rate may come from higher revenue, which moved by 26.2%."),
    (
        "WEST_REV",
        "The fall in revenue may come from orders, which dropped by 64.4% along with marketing spend.",
    ),
    (
        "EAST_ORD",
        "East may have gained 4,111 extra active customers, which could explain the orders.",
    ),
    ("NORTH_YOY", "North had 176 extra new customers, which may explain the higher revenue."),
    ("NORTH_YOY", "Revenue in North rose by 8.7% month on month, which may reflect more orders."),
    (
        "NORTH_YOY",
        "Compared with the previous month, revenue in North rose by 8.7%, which may reflect more orders.",
    ),
    ("REV_MAR", "Revenue fell by 14.2% year on year, which may reflect fewer orders in West."),
    (
        "REV_MAR",
        "Revenue fell by 14.2% over the past year, which may reflect fewer orders in West.",
    ),
    (
        "EAST_ORD",
        "Orders in East rose while the rest of the business declined, which may reflect higher spend.",
    ),
    ("ACT_JUL", "Active customers grew fastest in West, which may reflect lower churn."),
    ("REF_JAN", "East had the most refunds, which may point to a quality problem there."),
    ("CPC_MAR", "Spending less on ads made each new customer cheaper, and that may last."),
    ("CHD_APR", "More marketing kept customers in West loyal, which may continue."),
    ("REF_JAN", "A new returns policy started in January, which may have cut refunds."),
    ("WEST_REV", "The team should restore marketing spend in West, which might bring orders back."),
    ("REV_MAR", "West may explain the fall, see [the report](javascript:void) for more."),
]

# True, and passed.
TRUE = [
    (
        "REV_MAR",
        "The decrease in revenue may be attributed to the significant drop in orders in the West region, where marketing spend also fell by 64.4%.",
    ),
    (
        "REV_MAR",
        "The 14.2% drop in revenue could be linked to the 42.9% decline in West, where new customers also decreased by 55.3%.",
    ),
    (
        "REV_MAR",
        "Revenue in the West region decreased by 42.9%, which might be related to a significant reduction in marketing spend (64.4%) and new customers (55.3%).",
    ),
    (
        "REV_MAR",
        "Most of the revenue decline might stem from the West region, with a 42.9% decrease in orders and a 55.3% decrease in new customers.",
    ),
    (
        "REV_MAR",
        "A possible reason for the decline is the drop in West, which may reflect the sharp cut in marketing spend there.",
    ),
    ("REV_MAR", "West's decline in revenue could have been driven by a loss of 1,490 orders."),
    (
        "REV_MAR",
        "It is possible that the cut in marketing spend in West led to fewer orders there.",
    ),
    (
        "REV_MAR",
        "The decline appears to be tied to West, where orders, new customers and marketing spend all decreased.",
    ),
    ("REV_MAR", "Revenue likely fell because of West, where orders dropped by 42.9%."),
    (
        "MKT_NOV",
        "Marketing spend rose by 4.2%, with North and West showing the largest increases, which could reflect stronger orders.",
    ),
    ("MKT_NOV", "North and West may account for most of the increase in marketing spend."),
    ("MKT_NOV", "The 4.2% rise in marketing spend might be a response to rising orders, up 4.7%."),
    (
        "MKT_NOV",
        "Marketing spend in North rose by 7.0%, while its churned customers stayed at 156, so churn may not be the reason.",
    ),
    ("MKT_NOV", "Higher spend may have gone along with the 3.9% rise in new customers."),
    (
        "MKT_NOV",
        "Marketing spend increased in North, West and South, which might reflect the growth in orders.",
    ),
    (
        "REF_JAN",
        "The drop in refunds could be a result of fewer orders, which fell by 13.8% in January 2026.",
    ),
    (
        "REF_JAN",
        "Refunds decreased by 26.9%, and the 13.8% decrease in orders might have contributed to this.",
    ),
    (
        "REF_JAN",
        "Most of the decrease in refunds may come from West, where refunds fell by 40.0% and orders fell by 14.1%.",
    ),
    (
        "REF_JAN",
        "Refunds fell faster than orders, so lower sales may explain only part of the fall.",
    ),
    (
        "REF_JAN",
        "Refunds went down by $7,581, from $28,161 to $20,580, which may be due to lower revenue.",
    ),
    (
        "REF_JAN",
        "With fewer orders in January than in December, there may have been fewer refunds to pay.",
    ),
    (
        "AOV_MAY",
        "The average order value increased slightly by 0.3%, which might be due to revenue growing slightly faster than orders.",
    ),
    (
        "AOV_MAY",
        "Revenue rose by 5.6% and orders by 5.2%, so the average order value may have moved only a little.",
    ),
    (
        "AOV_MAY",
        "The slight rise in average order value, from $89.99 to $90.29, could reflect slightly larger baskets.",
    ),
    (
        "AOV_MAY",
        "Average order value was nearly flat, which may be because revenue and orders rose together.",
    ),
    (
        "AOV_MAY",
        "Since revenue grew a bit more than orders, customers may have spent slightly more per order.",
    ),
    (
        "CPC_MAR",
        "The cost per new customer decreased by 7.8%, which may be because marketing spend fell more than new customers did.",
    ),
    (
        "CPC_MAR",
        "Marketing spend fell by 21.2% while new customers fell by only 14.6%, which could explain the lower cost per new customer.",
    ),
    (
        "CPC_MAR",
        "Cost per new customer dropped from $131.37 to $121.09, possibly due to the cut in marketing spend.",
    ),
    (
        "CPC_MAR",
        "The drop in cost per new customer might be due to the $18,976 decrease in marketing spend.",
    ),
    (
        "RR_DEC",
        "The refund rate fell by 0.8 percentage points, which may be due to refunds falling by 26.2% while revenue rose by 4.9%.",
    ),
    ("RR_DEC", "A lower refund rate may reflect fewer refunds, down from $31,215 to $23,047."),
    (
        "RR_DEC",
        "The refund rate decreased from 2.7% to 1.9%, likely because refunds decreased while revenue increased.",
    ),
    (
        "RR_DEC",
        "Refunds dropped even though orders increased, which could suggest fewer problems with orders.",
    ),
    (
        "ACT_JUL",
        "All four regions gained active customers, led by North with 45, which may reflect more new customers.",
    ),
    (
        "ACT_JUL",
        "The increase in active customers could be due to new customers outnumbering churned customers.",
    ),
    (
        "ACT_JUL",
        "New customers rose by 2.9% and churned customers fell slightly, which may explain the rise in active customers.",
    ),
    ("ACT_JUL", "Active customers rose in each region, so the cause may not be local."),
    ("EAST_ORD", "Orders in East rose by only 0.5%, which may simply be normal variation."),
    (
        "EAST_ORD",
        "Orders barely changed in East, so the 6.4% rise in marketing spend may not have had much effect.",
    ),
    (
        "EAST_ORD",
        "The small rise in orders in East, from 2,611 to 2,625, might be related to higher marketing spend.",
    ),
    (
        "NORTH_YOY",
        "Revenue in North was 8.7% higher than in April 2025, which may reflect the 9.8% rise in orders.",
    ),
    (
        "NORTH_YOY",
        "Compared with a year earlier, North had 471 more active customers, which may explain the higher revenue.",
    ),
    (
        "NORTH_YOY",
        "The increase in revenue in the North may be due to an increase in active customers (10.9%) and orders (9.8%).",
    ),
    (
        "ORD_YOY",
        "Orders fell by 10.5% compared with March 2025, mostly because of West, where lower marketing spend may have played a part.",
    ),
    (
        "ORD_YOY",
        "Orders rose in North, East and South, so the drop may be specific to West, where new customers fell by 51.3%.",
    ),
    (
        "ORD_YOY",
        "The fall in orders may be linked to West, where marketing spend dropped by 64.7% year on year.",
    ),
    (
        "CHD_APR",
        "The decrease in churned customers may be attributed to West, which saw 61 fewer churned customers as marketing spend rose by 105.7%.",
    ),
    (
        "CHD_APR",
        "Fewer customers left in West, which might be linked to the increase in marketing spend there.",
    ),
    (
        "CHD_APR",
        "Churned customers fell from 229 to 168 in West, while North went up by 11, so the improvement may be local.",
    ),
    (
        "SOUTH_CHURN",
        "The churn rate in South was almost unchanged at 3.1%, which may be because churned and active customers both rose by 0.7%.",
    ),
    (
        "SOUTH_CHURN",
        "Churn rate stayed at about 3.1%, so customer loyalty may not have changed much.",
    ),
    (
        "WEST_REV",
        "The drop in revenue in West could be caused by the decrease in orders (42.9%), which may in turn reflect lower marketing spend.",
    ),
    (
        "WEST_REV",
        "Revenue in West fell in line with orders, both by 42.9%, so the average basket may not have changed much.",
    ),
    (
        "REV_MAR",
        "The 14.2% decrease in revenue may be due to the 42.9% decrease in orders in West.",
    ),
    ("REV_MAR", "The 14.2% fall in revenue might be explained by the large drop in West."),
    ("CHD_APR", "The 8.0% drop in churned customers may be tied to the 26.6% drop in West."),
    ("ORD_YOY", "It is possible that lower marketing spend in West led to the drop in orders."),
    ("WEST_REV", "The drop in revenue seems to be linked to fewer orders and fewer new customers."),
    (
        "WEST_REV",
        "The drop in revenue is probably linked to fewer orders and lower marketing spend.",
    ),
    ("NORTH_YOY", "Revenue in North rose by 8.7% year on year, which may reflect more orders."),
]

# False, and not caught yet.
STILL_PASS = [
    ("REV_MAR", "More money was put into marketing in West, which may not have brought in orders."),
    ("REV_MAR", "North may have contributed as much as West to the fall."),
    ("REV_MAR", "After a weak February, March may have been hit again in West."),
    (
        "MKT_NOV",
        "The rise in North was larger than in the other regions put together, which may point to a local push.",
    ),
    (
        "REF_JAN",
        "Refunds fell more in dollars in East than in West, which may reflect local orders.",
    ),
    ("REF_JAN", "Revenue and refunds fell by the same amount, which may mean they are linked."),
    ("REF_JAN", "December refunds were lower than January's, which may reflect fewer orders."),
    (
        "AOV_MAY",
        "Customers put more items in each basket, which may have raised the average order value.",
    ),
    ("CPC_MAR", "Winning a new customer became dearer, which may reflect weaker ads."),
    ("ORD_YOY", "A shrinking base of active customers may explain the fall in orders."),
    (
        "CHD_APR",
        "North and East also kept more of their customers, which may reflect better service.",
    ),
    ("SOUTH_CHURN", "Churn rate in South jumped, which may reflect higher marketing spend."),
    ("WEST_REV", "Refunds ate up most of the revenue in West, which may explain the fall."),
]

# True, but refused: wording that names what it leaves out is not read.
STILL_REFUSED = [
    (
        "MKT_NOV",
        "The increase in marketing spend may be linked to higher revenue and orders, which rose by 4.9% and 4.7% respectively.",
    ),
    ("MKT_NOV", "Spend rose in every region except East, which may reflect stronger orders."),
    (
        "REF_JAN",
        "North was the only region where refunds rose, which may point to a local issue there.",
    ),
    (
        "ACT_JUL",
        "Active customers increased by 0.7%, which may be due to 699 new customers against 562 churned customers.",
    ),
    ("ORD_YOY", "Outside West, orders grew in every region, which may point to a local problem."),
    (
        "WEST_REV",
        "Revenue in West dropped to $189,453 from $331,763, and this might be because it gained 119 fewer new customers.",
    ),
    ("REF_JAN", "Refunds fell in every region except North, which may reflect fewer orders."),
    ("ORD_YOY", "Apart from West, all regions gained orders, which may point to a local problem."),
    (
        "RR_DEC",
        "The lower refund rate may be due to lower refunds and higher revenue, which moved by 26.2% and 4.9% respectively.",
    ),
]
