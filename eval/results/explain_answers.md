# Explanation cases

## 1. Charles Leclerc, 2024 Monaco Grand Prix · predicted podium · finished P1

Leclerc from pole at Monaco 2024. Probability 78%, predicted Podium, actual finish P1.

<details><summary>Context given to the models</summary>

```
Driver: Charles Leclerc (Ferrari). Race: 2024 Monaco Grand Prix on 2024-05-26.
Prediction: podium probability 78%; predicted class: Podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 1
- "Pit-lane start" = no
- "Front row" = yes
- "Grid gap to teammate" = -2
- "Qualifying position" = 1
- "Gap to pole" = 0
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 60%
- "Driver average finish, last 5 races" = 3.20
- "Driver career podium rate" = 26%
- "Team podium rate, last 5 races" = 50%
- "Team points share, last 5 races" = 28%
- "Driver points vs. leader" = 70%
- "Driver championship position" = 2
- "Team points vs. leader" = 79%
- "Team championship position" = 2
- "Number of starters" = 20
- "Round of the season" = 8
- "Home race" = yes
- "Driver podium rate at this circuit" = 0%

Pushed up (strongest first):
- "Starting grid position" (1): strongly, about 50 percentage points
- "Team points share, last 5 races" (28%): slightly, about 8 percentage points
- "Driver podium rate, last 5 races" (60%): slightly, about 6 percentage points
Pushed down (strongest first):
- none

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Circuit de Monaco, starts 5, wins 0, podiums 0, best finish 4, last year raced here 2023
- Team reliability: its last 20 car starts at any circuit before this race: team Ferrari, car starts 20, finishes 18, did not finish 2, since 2023-11-05
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2024, races so far 7, grand prix points so far 101, wins so far 0, podiums so far 4
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

podium probability 78%; predicted class: Podium. The model counts the following features in favour: "Starting grid position" (1) – strongly, about 50 percentage points; "Team points share, last 5 races" (28%) – slightly, about 8 percentage points; "Driver podium rate, last 5 races" (60%) – slightly, about 6 percentage points. No features are listed as pushing the probability down.  

Background: Leclerc is starting from pole at Monaco, his season so far includes four podiums from seven races, and Ferrari has finished 18 of its last 20 starts overall.

**openai/gpt-oss-20b** · fidelity 100% / 100%

The model predicts a 78 % chance that Charles Leclerc will finish on the podium, classifying the result as “Podium” (the model’s threshold for a podium is 41 %).

The prediction is driven by three features that the model counts in favour. “Starting grid position” at 1 gives the strongest boost, about 50 percentage points. “Team points share, last 5 races” at 28 % adds a smaller lift, about 8 percentage points. “Driver podium rate, last 5 races” at 60 % contributes another modest increase, about 6 percentage points. No feature pushes the probability down.

Background: Leclerc has already secured four podiums in the first seven races of the season, and Ferrari has shown strong reliability with only two retirements in their last 20 starts.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 78% podium probability, classifying Charles Leclerc as "Podium". The strongest factor pushing this probability up is "Starting grid position", which the model counts in favour by about 50 percentage points. This is followed by "Team points share, last 5 races", which weighs in favour by about 8 percentage points, and "Driver podium rate, last 5 races", adding about 6 percentage points. No features pushed the probability down. As background, Leclerc has not finished on the podium at Monaco in his previous five starts, with a best finish of fourth.

**qwen2.5:3b** · fidelity 100% / 60%

The predicted podium probability is 78%, and the model predicts a podium. The main contributors are:
- "Starting grid position" (1): strongly, about 50 percentage points
- "Team points share, last 5 races" (28%): slightly, about 8 percentage points

The model relies on these features in general:
- "Starting grid position" 40%
- "Team points share, last 5 races" 12%
- "Driver career podium rate" 8%
- "Driver podium rate, last 5 races" 8%
- "Driver points vs. leader" 5%
- "Gap to pole" 5%

None of the features were pushed down. The pre-race graph facts show that the driver has a good record at this circuit and the team has a good reliability record.

## 2. Max Verstappen, 2023 Belgian Grand Prix · predicted podium · finished P1

Verstappen at Spa 2023 (started 6th after a gearbox penalty). Probability 52%, predicted Podium, actual finish P1.

<details><summary>Context given to the models</summary>

```
Driver: Max Verstappen (Red Bull). Race: 2023 Belgian Grand Prix on 2023-07-30.
Prediction: podium probability 52%; predicted class: Podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 6
- "Pit-lane start" = no
- "Front row" = no
- "Grid gap to teammate" = 4
- "Qualifying position" = 1
- "Gap to pole" = 0
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 100%
- "Driver average finish, last 5 races" = 1
- "Driver career podium rate" = 51%
- "Team podium rate, last 5 races" = 70%
- "Team points share, last 5 races" = 37%
- "Driver points vs. leader" = 100%
- "Driver championship position" = 1
- "Team points vs. leader" = 100%
- "Team championship position" = 1
- "Number of starters" = 20
- "Round of the season" = 12
- "Home race" = no
- "Driver podium rate at this circuit" = 50%

Pushed up (strongest first):
- "Starting grid position" (6): moderately, about 24 percentage points
- "Driver podium rate, last 5 races" (100%): slightly, about 11 percentage points
- "Team points share, last 5 races" (37%): slightly, about 10 percentage points
Pushed down (strongest first):
- "Reached Q3" (yes): very slightly, about 2 percentage points

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Circuit de Spa-Francorchamps, starts 8, wins 2, podiums 4, best finish 1, last year raced here 2022
- Team reliability: its last 20 car starts at any circuit before this race: team Red Bull, car starts 20, finishes 20, did not finish 0, since 2023-03-19
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2023, races so far 11, grand prix points so far 267, wins so far 9, podiums so far 11
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

podium probability 52%; predicted class: Podium. The model counts the following in favour: "Starting grid position" (6) – moderately, about 24 percentage points; "Driver podium rate, last 5 races" (100%) – slightly, about 11 percentage points; "Team points share, last 5 races" (37%) – slightly, about 10 percentage points. It weighs against: "Reached Q3" (yes) – very slightly, about 2 percentage points. Background: Max Verstappen has already secured 9 wins and 11 podiums in the first 11 races of the 2023 season, showing dominant form heading into Spa‑Francorchamps.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Podium probability 52%; predicted class: Podium.  
The model counts the following in favour: “Starting grid position” (moderately, about 24 percentage points) and “Driver podium rate, last 5 races” (slightly, about 11 percentage points) and “Team points share, last 5 races” (slightly, about 10 percentage points).  
The model weighs “Reached Q3” against the prediction (very slightly, about 2 percentage points).  
Background: Max Verstappen has already won 9 races and taken 11 podiums in the 2023 season before this event.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 52% podium probability, classifying Max Verstappen as "Podium".

Three factors push this probability up. First, "Starting grid position" (6) contributes moderately, adding about 24 percentage points. Second, "Driver podium rate, last 5 races" (100%) adds slightly, about 11 percentage points. Third, "Team points share, last 5 races" (37%) adds slightly, about 10 percentage points.

One factor pushes the probability down. "Reached Q3" (yes) weighs against the prediction very slightly, subtracting about 2 percentage points.

As background, these facts are not model inputs: Verstappen has won two of his eight starts at Spa-Francorchamps, and Red Bull’s cars have finished all twenty of their recent starts without retirement.

**qwen2.5:3b** · fidelity 100% / 80%

The predicted podium probability is 52%, and the model predicts a podium. The main contributors are:
- "Starting grid position" (6): pushed up by about 24 percentage points
- "Driver podium rate, last 5 races" (100%): pushed up by about 11 percentage points
- "Team points share, last 5 races" (37%): pushed up by about 10 percentage points

Pushed down:
- "Reached Q3" (yes): pushed down by about 2 percentage points

The model relies on these features:
- "Starting grid position" 40%
- "Team points share, last 5 races" 12%
- "Driver career podium rate" 8%
- "Driver podium rate, last 5 races" 8%
- "Driver points vs. leader" 5%

Pre-race graph facts:
- Max Verstappen has a good record at Spa-Francorchamps, with 4 podiums out of 8 starts.
- Red Bull's reliability is strong, with no finishes in 20 starts since 2023-03-19.
- Verstappen has been performing well this season, with 11 podiums out of 11 races.

## 3. Lewis Hamilton, 2023 Belgian Grand Prix · predicted podium · finished P4 (miss)

the chat example: Hamilton at Spa 2023 with the grid given as P3. Probability 58%, predicted Podium, actual finish P4.

<details><summary>Context given to the models</summary>

```
Driver: Lewis Hamilton (Mercedes). Race: 2023 Belgian Grand Prix on 2023-07-30.
Prediction: podium probability 58%; predicted class: Podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 3
- "Pit-lane start" = no
- "Front row" = no
- "Grid gap to teammate" = -5
- "Qualifying position" = 4
- "Gap to pole" = 0.87
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 60%
- "Driver average finish, last 5 races" = 4
- "Driver career podium rate" = 61%
- "Team podium rate, last 5 races" = 40%
- "Team points share, last 5 races" = 20%
- "Driver points vs. leader" = 47%
- "Driver championship position" = 4
- "Team points vs. leader" = 49%
- "Team championship position" = 2
- "Number of starters" = 20
- "Round of the season" = 12
- "Home race" = no
- "Driver podium rate at this circuit" = 62%

Pushed up (strongest first):
- "Starting grid position" (3): strongly, about 44 percentage points
- "Team points share, last 5 races" (20%): slightly, about 9 percentage points
- "Driver podium rate, last 5 races" (60%): slightly, about 8 percentage points
Pushed down (strongest first):
- none

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Circuit de Spa-Francorchamps, starts 16, wins 4, podiums 10, best finish 1, last year raced here 2022
- Team reliability: its last 20 car starts at any circuit before this race: team Mercedes, car starts 20, finishes 18, did not finish 2, since 2023-03-19
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2023, races so far 11, grand prix points so far 131, wins so far 0, podiums so far 4
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

podium probability 58%; predicted class: Podium. The model counts the following features in favour: "Starting grid position" (3) – strongly, about 44 percentage points; "Team points share, last 5 races" (20%) – slightly, about 9 percentage points; "Driver podium rate, last 5 races" (60%) – slightly, about 8 percentage points. No features are listed as pushing the probability down.  

Background: Hamilton has already earned four podiums in the first eleven races of the 2023 season, and Mercedes has finished 18 of its last 20 starts overall.

**openai/gpt-oss-20b** · fidelity 100% / 100%

The model predicts a 58 % chance that Lewis Hamilton will finish on the podium, classifying the result as “Podium” (the model’s threshold is 41 %).  

The prediction is driven mainly by three features. “Starting grid position” at 3 gives the model a strong boost, adding about 44 percentage points. “Team points share, last 5 races” at 20 % contributes a smaller lift of about 9 percentage points. “Driver podium rate, last 5 races” at 60 % adds roughly 8 percentage points. No feature pulls the probability down.  

Background: Hamilton has a solid track record at Spa, with 10 podiums in 16 starts, and Mercedes has shown good reliability, finishing 18 of 20 recent starts.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 58% podium probability, classifying Lewis Hamilton as "Podium".

Three factors pushed this probability up. First, "Starting grid position" (3) strongly pushed the odds up by about 44 percentage points; the model counts this in favour. Second, "Team points share, last 5 races" (20%) slightly pushed the odds up by about 9 percentage points, which the model weighs in favour. Third, "Driver podium rate, last 5 races" (60%) slightly pushed the odds up by about 8 percentage points, also counted in favour. No features pushed the probability down.

As background, these facts are not inputs of the model: Hamilton has 10 podiums in 16 starts at Spa-Francorchamps, and Mercedes finished 18 of its last 20 car starts.

**qwen2.5:3b** · fidelity 100% / 60%

The predicted podium probability is 58%, and the model predicts a podium. The main contributors are:
- "Starting grid position" (3): strongly, about 44 percentage points
- "Team points share, last 5 races" (20%): slightly, about 9 percentage points
- "Driver podium rate, last 5 races" (60%): slightly, about 8 percentage points

None of the features pushed it down. The model relies on these features in general:
- "Starting grid position" 40%
- "Team points share, last 5 races" 12%
- "Driver career podium rate" 8%
- "Driver podium rate, last 5 races" 8%
- "Driver points vs. leader" 5%
- "Gap to pole" 5%

Background: Lewis Hamilton's record at Spa-Francorchamps is strong, with 10 podiums out of 16 starts. Mercedes has had a reliable record at this circuit, with 18 finishes out of 20 starts since 2023-03-19. Before this race, Hamilton has 131 points in 11 races, with 4 podiums.

## 4. Carlos Sainz, 2022 Japanese Grand Prix · predicted podium · finished P19 (miss)

Sainz at Suzuka 2022 (crashed on lap 1). Probability 67%, predicted Podium, actual finish not classified.

<details><summary>Context given to the models</summary>

```
Driver: Carlos Sainz (Ferrari). Race: 2022 Japanese Grand Prix on 2022-10-09.
Prediction: podium probability 67%; predicted class: Podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 3
- "Pit-lane start" = no
- "Front row" = no
- "Grid gap to teammate" = 1
- "Qualifying position" = 3
- "Gap to pole" = 0.06
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 40%
- "Driver average finish, last 5 races" = 4.40
- "Driver career podium rate" = 9%
- "Team podium rate, last 5 races" = 50%
- "Team points share, last 5 races" = 25%
- "Driver points vs. leader" = 59%
- "Driver championship position" = 5
- "Team points vs. leader" = 76%
- "Team championship position" = 2
- "Number of starters" = 20
- "Round of the season" = 18
- "Home race" = no
- "Driver podium rate at this circuit" = 0%

Pushed up (strongest first):
- "Starting grid position" (3): strongly, about 50 percentage points
- "Team points share, last 5 races" (25%): slightly, about 9 percentage points
- "Driver podium rate, last 5 races" (40%): slightly, about 8 percentage points
Pushed down (strongest first):
- none

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Suzuka Circuit, starts 5, wins 0, podiums 0, best finish 5, last year raced here 2019
- Team reliability: its last 20 car starts at any circuit before this race: team Ferrari, car starts 20, finishes 16, did not finish 4, since 2022-06-12
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2022, races so far 17, grand prix points so far 191, wins so far 1, podiums so far 8
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

Podium probability 67%; predicted class: Podium. The model counts the “Starting grid position” (3) in favour, a strong boost of about 50 percentage points. It also weighs “Team points share, last 5 races” (25%) slightly higher, adding about 9 percentage points, and “Driver podium rate, last 5 races” (40%) slightly, adding about 8 percentage points. No features pushed the probability down.  

Background: Sainz starts third at Suzuka, his best finish there previously was fifth, and Ferrari has been reliable with 16 finishes out of 20 recent starts.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Podium probability 67%; predicted class: Podium.  
The model counts the following in favour: “Starting grid position” (3) strongly, about 50 percentage points; “Team points share, last 5 races” (25%) slightly, about 9 percentage points; “Driver podium rate, last 5 races” (40%) slightly, about 8 percentage points.  
No feature pushes the probability down.  
Background: Sainz has already earned 8 podiums this season before the Japanese Grand Prix.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 67% podium probability, classifying Carlos Sainz as "Podium". The strongest factor pushing this probability up is "Starting grid position", which the model counts in favour by about 50 percentage points. This is followed by "Team points share, last 5 races", which adds about 9 percentage points, and "Driver podium rate, last 5 races", contributing about 8 percentage points. No features weighed against the prediction. As background, Sainz had not finished on the podium at Suzuka in his previous five starts there.

**qwen2.5:3b** · fidelity 100% / 75%

The predicted podium probability is 67%, and the model predicts a podium. The main factors pushing this up are:
- Starting grid position (3): about 50 percentage points
- Team points share, last 5 races (25%): about 9 percentage points

The model relies on these features in general:
- Starting grid position 40%
- Team points share, last 5 races 12%
- Driver career podium rate 8%
- Driver podium rate, last 5 races 8%
- Driver points vs. leader 5%

None of the pushed down features had a significant impact. The model doesn't consider "Pit-lane start", "No qualifying record", "Home race", or "Driver podium rate at this circuit" as reasons.

## 5. Lewis Hamilton, 2022 Monaco Grand Prix · predicted no podium · finished P8

Hamilton at Monaco 2022 from 8th. Probability 8%, predicted Not podium, actual finish P8.

<details><summary>Context given to the models</summary>

```
Driver: Lewis Hamilton (Mercedes). Race: 2022 Monaco Grand Prix on 2022-05-29.
Prediction: podium probability 8%; predicted class: Not podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 8
- "Pit-lane start" = no
- "Front row" = no
- "Grid gap to teammate" = 2
- "Qualifying position" = 8
- "Gap to pole" = 1.66
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 0%
- "Driver average finish, last 5 races" = 7.60
- "Driver career podium rate" = 62%
- "Team podium rate, last 5 races" = 20%
- "Team points share, last 5 races" = 18%
- "Driver points vs. leader" = 42%
- "Driver championship position" = 6
- "Team points vs. leader" = 62%
- "Team championship position" = 3
- "Number of starters" = 20
- "Round of the season" = 7
- "Home race" = no
- "Driver podium rate at this circuit" = 50%

Pushed up (strongest first):
- "Team points share, last 5 races" (18%): slightly, about 3 percentage points
- "Starting grid position" (8): slightly, about 2 percentage points
- "Driver career podium rate" (62%): slightly, about 2 percentage points
Pushed down (strongest first):
- "Driver podium rate, last 5 races" (0%): very slightly, about 2 percentage points
- "Qualifying position" (8): very slightly, about 2 percentage points
- "Reached Q3" (yes): very slightly, about 1 percentage points

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Circuit de Monaco, starts 14, wins 3, podiums 7, best finish 1, last year raced here 2021
- Team reliability: its last 20 car starts at any circuit before this race: team Mercedes, car starts 20, finishes 19, did not finish 1, since 2021-11-14
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2022, races so far 6, grand prix points so far 46, wins so far 0, podiums so far 1
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

Podium probability 8%; predicted class Not podium.  

The model counts “Team points share, last 5 races” (slightly, about 3 percentage points) and “Starting grid position” (slightly, about 2 percentage points) and “Driver career podium rate” (slightly, about 2 percentage points) in favour of a podium.  

It weighs “Driver podium rate, last 5 races” (very slightly, about 2 percentage points) and “Qualifying position” (very slightly, about 2 percentage points) and “Reached Q3” (very slightly, about 1 percentage point) against a podium.  

Background: Hamilton has a strong career podium rate of 62 % and a solid recent team points share, but his recent five‑race podium rate is 0 % and he qualified eighth, which the model discounts.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Predicted podium probability: 8 %; predicted class: Not podium (the model says podium from 41 %).  
The model counts the following in favour: “Team points share, last 5 races” (18 %) slightly, about 3 percentage points; “Starting grid position” (8) slightly, about 2 percentage points; “Driver career podium rate” (62 %) slightly, about 2 percentage points.  
The model weighs these against: “Driver podium rate, last 5 races” (0 %) very slightly, about 2 percentage points; “Qualifying position” (8) very slightly, about 2 percentage points; “Reached Q3” (yes) very slightly, about 1 percentage point.  
Background: Lewis Hamilton has a strong record at Monaco, with 3 wins and 7 podiums in 14 starts.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts an 8% podium probability, classifying Lewis Hamilton as "Not podium".

The model counts "Team points share, last 5 races" in favour, adding about 3 percentage points. It also weighs "Starting grid position" and "Driver career podium rate" in favour, each contributing about 2 percentage points.

Conversely, the model weighs "Driver podium rate, last 5 races" against the prediction, subtracting about 2 percentage points. It also counts "Qualifying position" against, removing about 2 percentage points, and "Reached Q3" against, removing about 1 percentage point.

As background, Hamilton has previously secured seven podiums at this circuit in fourteen starts.

**qwen2.5:3b** · fidelity 100% / 86%

The predicted podium probability is 8%, and the model predicts a "Not podium" result. The model counts "Team points share, last 5 races" (18%) and "Starting grid position" (8) in favor, while "Driver podium rate, last 5 races" (0%) and "Qualifying position" (8) weigh against it.

"Team points share, last 5 races" pushed it up slightly, about 3 percentage points. "Starting grid position" also pushed it up slightly, about 2 percentage points. "Driver career podium rate" (62%) pushed it up slightly, about 2 percentage points.

"Driver podium rate, last 5 races" (0%) pushed it down very slightly, about 2 percentage points. "Qualifying position" (8) pushed it down very slightly, about 2 percentage points. "Reached Q3" (yes) pushed it down very slightly, about 1 percentage point.

The model relies on "Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, and "Gap to pole" 5% in general.

## 6. Max Verstappen, 2024 São Paulo Grand Prix · predicted no podium · won (miss)

Verstappen at Interlagos 2024 from 17th. Probability 10%, predicted Not podium, actual finish P1.

<details><summary>Context given to the models</summary>

```
Driver: Max Verstappen (Red Bull). Race: 2024 São Paulo Grand Prix on 2024-11-03.
Prediction: podium probability 10%; predicted class: Not podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 17
- "Pit-lane start" = no
- "Front row" = no
- "Grid gap to teammate" = 5
- "Qualifying position" = 12
- "Gap to pole" = 5.23
- "Reached Q3" = no
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 40%
- "Driver average finish, last 5 races" = 4.40
- "Driver career podium rate" = 54%
- "Team podium rate, last 5 races" = 20%
- "Team points share, last 5 races" = 14%
- "Driver points vs. leader" = 100%
- "Driver championship position" = 1
- "Team points vs. leader" = 90%
- "Team championship position" = 3
- "Number of starters" = 18
- "Round of the season" = 21
- "Home race" = no
- "Driver podium rate at this circuit" = 62%

Pushed up (strongest first):
- "Driver points vs. leader" (100%): moderately, about 4 percentage points
- "Team points share, last 5 races" (14%): slightly, about 4 percentage points
- "Driver championship position" (1): slightly, about 3 percentage points
Pushed down (strongest first):
- "Starting grid position" (17): moderately, about 16 percentage points
- "Qualifying position" (12): very slightly, about 1 percentage points
- "Gap to pole" (5.23): very slightly, about 1 percentage points

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Autódromo José Carlos Pace, starts 8, wins 2, podiums 5, best finish 1, last year raced here 2023
- Team reliability: its last 20 car starts at any circuit before this race: team Red Bull, car starts 20, finishes 19, did not finish 1, since 2024-06-30
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2024, races so far 20, grand prix points so far 330, wins so far 7, podiums so far 12
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

Podium probability 10%; predicted class Not podium.  

The model counts “Driver points vs. leader” (100 %) in favour, adding a moderate boost of about 4 percentage points. “Team points share, last 5 races” (14 %) also pushes the chance up slightly, about 4 percentage points, and “Driver championship position” (1) adds a slight increase of about 3 percentage points.  

Conversely, the model weighs “Starting grid position” (17) against a podium, pulling the probability down moderately by about 16 percentage points. “Qualifying position” (12) and “Gap to pole” (5.23) each nudge it down very slightly, about 1 percentage point each.  

Background: Verstappen has already secured 12 podiums this season and leads the championship, but starting 17th on a 18‑car grid heavily offsets those strengths in the model’s view.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Podium probability: 10 %; predicted class: Not podium (the model says podium from 41 %).  

The model counts the following in favour: “Driver points vs. leader” (100 %) moderately, about 4 percentage points; “Team points share, last 5 races” (14 %) slightly, about 4 percentage points; “Driver championship position” (1) slightly, about 3 percentage points.  

It weighs against: “Starting grid position” (17) moderately, about 16 percentage points; “Qualifying position” (12) very slightly, about 1 percentage point; “Gap to pole” (5.23) very slightly, about 1 percentage point.  

Background: Max Verstappen has already won 7 races and taken 12 podiums this season, showing strong form before São Paulo.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 10% podium probability, classifying Max Verstappen as "Not podium".

Several factors weigh against a top-three finish. The model counts "Starting grid position" (17) in favour of a lower probability, weighing this against the driver moderately, about 16 percentage points. It also weighs "Qualifying position" (12) and "Gap to pole" (5.23) against the prediction, each very slightly, about 1 percentage point.

Conversely, the model counts "Driver points vs. leader" (100%) in favour, moderately, about 4 percentage points. It also counts "Team points share, last 5 races" (14%) and "Driver championship position" (1) in favour, each slightly, about 4 and 3 percentage points respectively.

As background, these facts are not inputs of the model: Verstappen has won two of his eight starts at this circuit, and Red Bull has finished 19 of its last 20 car starts.

**qwen2.5:3b** · fidelity 100% / 71%

The predicted podium probability is 10%, and the model predicts a "Not podium" result. The model relies on "Driver points vs. leader" (100%) and "Team points share, last 5 races" (14%) to push the probability up, while "Starting grid position" (17%) and "Qualifying position" (12) push it down.

"Driver points vs. leader" counts in favor by about 4 percentage points, and "Team points share, last 5 races" adds about 4 percentage points. On the other hand, "Starting grid position" weighs against by about 16 percentage points, and "Qualifying position" weighs against by about 1 percentage point each. The model also considers "Driver championship position" (1) and "Gap to pole" (5.23) but gives them very small contributions.

The model relies on "Starting grid position" (40%), "Team points share, last 5 races" (12%), "Driver career podium rate" (8%), "Driver podium rate, last 5 races" (8%), "Driver points vs. leader" (5%), and "Gap to pole" (5%) in general. Features like "Pit-lane start", "No qualifying record", "Home race", and "Driver podium rate at this circuit" have zero weight and are not considered.

Pre-race graph facts show that Max Verstappen has a strong record at this circuit with 5 podiums out of 8 starts. His team, Red Bull, has a good reliability record with 19 finishes out of 20 starts. Before this race, Verstappen has 7 wins and 12 podiums in 20 races.

## 7. Sergio Pérez, 2023 Australian Grand Prix · pit-lane start

Pérez at Melbourne 2023 from the pit lane. Probability 19%, predicted Not podium, actual finish P5.

<details><summary>Context given to the models</summary>

```
Driver: Sergio Pérez (Red Bull). Race: 2023 Australian Grand Prix on 2023-04-02.
Prediction: podium probability 19%; predicted class: Not podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 19
- "Pit-lane start" = yes
- "Front row" = no
- "Grid gap to teammate" = 18
- "Qualifying position" = 20
- "Gap to pole" = unknown
- "Reached Q3" = no
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 80%
- "Driver average finish, last 5 races" = 3.20
- "Driver career podium rate" = 12%
- "Team podium rate, last 5 races" = 80%
- "Team points share, last 5 races" = 36%
- "Driver points vs. leader" = 98%
- "Driver championship position" = 2
- "Team points vs. leader" = 100%
- "Team championship position" = 1
- "Number of starters" = 20
- "Round of the season" = 3
- "Home race" = no
- "Driver podium rate at this circuit" = 10%

Pushed up (strongest first):
- "Team points share, last 5 races" (36%): moderately, about 7 percentage points
- "Driver points vs. leader" (98%): slightly, about 7 percentage points
- "Driver podium rate, last 5 races" (80%): slightly, about 7 percentage points
Pushed down (strongest first):
- "Starting grid position" (19): moderately, about 20 percentage points
- "Qualifying position" (20): very slightly, about 2 percentage points

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Albert Park Grand Prix Circuit, starts 10, wins 0, podiums 1, best finish 2, last year raced here 2022
- Team reliability: its last 20 car starts at any circuit before this race: team Red Bull, car starts 20, finishes 20, did not finish 0, since 2022-09-04
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2023, races so far 2, grand prix points so far 43, wins so far 1, podiums so far 2
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

podium probability 19%; predicted class: Not podium.  
The model counts “Team points share, last 5 races” (36%) in favour, moderately, about 7 percentage points, and also weighs “Driver points vs. leader” (98%) slightly, about 7 percentage points, plus “Driver podium rate, last 5 races” (80%) slightly, about 7 percentage points, up. It weighs “Starting grid position” (19) against the outcome, moderately, about 20 percentage points, and “Qualifying position” (20) very slightly, about 2 percentage points, down.  

Background: Pérez has already secured two podiums in the first two races of the 2023 season, though his best finish at Albert Park previously was second.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Podium probability: 19%; predicted class: Not podium (the model says podium from 41%).

The model counts the following in favour: "Team points share, last 5 races" (36%) moderately, about 7 percentage points; "Driver points vs. leader" (98%) slightly, about 7 percentage points; "Driver podium rate, last 5 races" (80%) slightly, about 7 percentage points. It weighs against: "Starting grid position" (19) moderately, about 20 percentage points; "Qualifying position" (20) very slightly, about 2 percentage points.

Background: The driver has already secured two podiums in the first two races of the season, showing strong early-season form.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 19% podium probability, classifying Sergio Pérez as "Not podium".

Several factors push the probability up. The model counts "Team points share, last 5 races" in favour, contributing moderately, about 7 percentage points. It also weighs "Driver points vs. leader" and "Driver podium rate, last 5 races" in favour, each slightly, about 7 percentage points.

Conversely, two features push the probability down. The model weighs "Starting grid position" against the prediction, contributing moderately, about 20 percentage points. It also weighs "Qualifying position" against, very slightly, about 2 percentage points.

As background, these facts are not inputs of the model: Pérez has one podium in ten starts at Albert Park, and Red Bull has finished all twenty of its recent car starts.

**qwen2.5:3b** · fidelity 80% / 75%

The predicted podium probability is 19%, and the model predicts Sergio Pérez won't make the podium. The model relies on "Team points share, last 5 races" (36%) and "Driver points vs. leader" (98%) to push the probability up, each about 7 percentage points. "Starting grid position" (19) pushes it down, about 20 percentage points. Other factors like "Driver podium rate, last 5 races" (80%) and "Driver career podium rate" (12%) also play a role, but in a smaller way. The model doesn't consider "Pit-lane start", "No qualifying record", "Home race", or "Driver podium rate at this circuit" at all.

Pre-race graph facts show Pérez has a good record at this circuit, but his team's reliability is strong. He's been performing well in the season so far, with 43 points and 2 podiums.

## 8. Lando Norris, 2024 Saudi Arabian Grand Prix · what-if grid

Norris at Jeddah 2024 if he had started from pole (he started 6th). Probability 50%, predicted Podium, actual finish P8.

<details><summary>Context given to the models</summary>

```
Driver: Lando Norris (McLaren). Race: 2024 Saudi Arabian Grand Prix on 2024-03-09.
Prediction: podium probability 50%; predicted class: Podium (the model says podium from 41%).

Feature values:
- "Starting grid position" = 1
- "Pit-lane start" = no
- "Front row" = yes
- "Grid gap to teammate" = -4
- "Qualifying position" = 6
- "Gap to pole" = 0.75
- "Reached Q3" = yes
- "No qualifying record" = no
- "Driver podium rate, last 5 races" = 20%
- "Driver average finish, last 5 races" = 7.60
- "Driver career podium rate" = 12%
- "Team podium rate, last 5 races" = 10%
- "Team points share, last 5 races" = 13%
- "Driver points vs. leader" = 31%
- "Driver championship position" = 6
- "Team points vs. leader" = 27%
- "Team championship position" = 4
- "Number of starters" = 20
- "Round of the season" = 2
- "Home race" = no
- "Driver podium rate at this circuit" = 0%

Pushed up (strongest first):
- "Starting grid position" (1): strongly, about 40 percentage points
- "Team points share, last 5 races" (13%): slightly, about 8 percentage points
- "Front row" (yes): slightly, about 7 percentage points
Pushed down (strongest first):
- "Team podium rate, last 5 races" (10%): very slightly, about 2 percentage points

What the model relies on in general (Milestone 1, share of all contributions on 2020-21 races):
"Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, "Gap to pole" 5%.
Zero weight (never a reason): "Pit-lane start", "No qualifying record", "Home race", "Driver podium rate at this circuit".

Pre-race graph facts (only races before this one):
- Driver's record at this circuit in earlier races: circuit Jeddah Corniche Circuit, starts 3, wins 0, podiums 0, best finish 7, last year raced here 2023
- Team reliability: its last 20 car starts at any circuit before this race: team McLaren, car starts 20, finishes 18, did not finish 2, since 2023-09-03
- Driver's season so far, before the race (Grand Prix results; sprint points not included): season 2024, races so far 1, grand prix points so far 8, wins so far 0, podiums so far 0
```
</details>

**openai/gpt-oss-120b** · fidelity 100% / 100%

podium probability 50%; predicted class: Podium. The model counts “Starting grid position” (1) in favour, strongly, about 40 percentage points; it weighs “Team points share, last 5 races” (13%) in favour, slightly, about 8 percentage points; and it counts “Front row” (yes) in favour, slightly, about 7 percentage points. It pushes the chance down by weighing “Team podium rate, last 5 races” (10%) against the result, very slightly, about 2 percentage points.  

Background: McLaren has finished 18 of its last 20 car starts overall, showing strong recent reliability.

**openai/gpt-oss-20b** · fidelity 100% / 100%

Podium probability 50 %; predicted class: Podium (the model says podium from 41 %).  
The model counts “Starting grid position” in favour, adding about 40 percentage points. It also weighs “Team points share, last 5 races” and “Front row” slightly, each about 7–8 percentage points.  
The model weighs “Team podium rate, last 5 races” against the prediction, subtracting about 2 percentage points.  
Background: Lando Norris has never finished on the podium at Jeddah, and McLaren has finished 18 of 20 cars in recent races.

**qwen/qwen3.8-27b** · fidelity 100% / 100%

The model predicts a 50% podium probability, classifying Lando Norris as "Podium". The strongest factor pushing this probability up is "Starting grid position", which the model counts in favour by about 40 percentage points. This is supported by "Team points share, last 5 races", weighing about 8 percentage points in favour, and "Front row", adding about 7 percentage points. The only factor weighing against the prediction is "Team podium rate, last 5 races", which reduces the probability by about 2 percentage points. As background, these facts are not inputs of the model: Norris has never finished on the podium at this circuit in previous races, with a best finish of seventh.

**qwen2.5:3b** · fidelity 100% / 57%

The predicted podium probability is 50%, and the model predicts a podium. The "Starting grid position" pushed it up by about 40 percentage points, and "Team points share, last 5 races" pushed it up by about 8 percentage points. "Front row" also pushed it up by about 7 percentage points. "Team podium rate, last 5 races" pushed it down by about 2 percentage points.

The model relies on "Starting grid position" 40%, "Team points share, last 5 races" 12%, "Driver career podium rate" 8%, "Driver podium rate, last 5 races" 8%, "Driver points vs. leader" 5%, and "Gap to pole" 5%.

Pre-race graph facts:
- The driver's record at this circuit: starts 3, podiums 0, best finish 7.
- Team reliability: 18 out of 20 starts since 2023-09-03, no finishes outside the top 10.
- Driver's season so far: 8 points, 0 wins, 0 podiums.
