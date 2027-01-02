# Demo script: three minutes

**Before you start:** run `.\scripts\run.ps1`, open http://localhost:8000 and ask one question so the model is already loaded. Reload the page.

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the empty screen | "A manager sees a number move and waits days for an analyst. This answers in one question. This company is made up: two years, four regions." |
| 0:20 | Ask **Why did revenue drop in March?** | "The model is writing one SQL query. It never calculates a number." |
| 0:45 | Point to the number, then the front line on the chart | "Revenue fell 14.2% against February. Code worked that out, not the model." |
| 1:05 | Point to the regions | "Almost all of it is West." |
| 1:20 | Point to the dashed panel | "This part is a guess, so it has a dashed edge and says so. If the model cites a number that is not in the facts, the app throws the text away." |
| 1:45 | Open the SQL | "This is exactly what ran. It was checked first, and the login can only read this one table." |
| 2:05 | Show the follow-up and its SQL, then click it | "It proposes the next question, but nothing runs until I click." |
| 2:30 | Ask **What is our share price?** | "It says when it does not know." |
| 2:40 | Switch to **Real shop** and ask **Why did revenue drop in December 2010?** | "The same app on a real shop's sales, in pounds." |
| 2:50 | Close | "Numbers from code, guesses marked as guesses, and nothing runs without you." |

**If the model is slow:** talk through "How it works" in the README while it loads.
**If the model is down:** show the message. Your question is still in the box, and that is part of the design.
