# Chatbot answers: bot_answers_questions_1960_2022_more

## 1. How many wins did Nigel Mansell achieve in 1992?

`answer` · intent `driver_season_stats` ✓ · template `driver_season_stats` · rows 1.0

**gpt-oss-20b**:

Nigel Mansell won 9 races in 1992, out of the 16 Grand Prix he entered, earning 108.0 points and finishing 12 times on the podium. These figures cover Grand Prix results in the knowledge graph only; sprint races are not included.

**qwen2.5-3b-local**:

Nigel Mansell achieved 9 wins in 1992. This data covers Grand Prix results only and excludes sprint races.

## 2. What was Kimi Räikkönen's points total in 2007?

`answer` · intent `driver_season_stats` ✓ · template `driver_season_stats` · rows 1.0

**gpt-oss-20b**:

Kimi Räikkönen scored 110.0 points in 2007.  
These figures come from Grand Prix results only and do not include sprint races.

**qwen2.5-3b-local**:

Kimi Räikkönen scored 110.0 points in the 2007 season. This includes 6 wins and 12 podium finishes. The data covers Grand Prix results only and excludes sprint races.

## 3. How many podiums did Ayrton Senna get in 1988? || And in 1991?

`answer` · intent `driver_season_stats` ✓ · template `driver_season_stats` · rows 1.0

**gpt-oss-20b**:

Ayrton Senna competed in 16 races in 1991, scored 96.0 points, won 7 of those races, finished on the podium 12 times, and averaged a 3.38‑place finish. These figures cover Grand Prix results only and exclude sprint races.

**qwen2.5-3b-local**:

In 1991, Ayrton Senna had 7 wins and 12 podium finishes. The results cover Grand Prix results only and exclude sprint races.

## 4. How many races did Hill win in 1996? || Damon

`refused` · intent `out_of_scope` ✗ (expected driver_season_stats) · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 5. How many wins did Ayrton Senna have at Monaco?

`answer` · intent `driver_circuit_record` ✓ · template `driver_circuit_record` · rows 1.0

**gpt-oss-20b**:

Ayrton Senna won 6 races at the Circuit de Monaco.  
These figures come from Grand Prix data only and do not include sprint races.

**qwen2.5-3b-local**:

Ayrton Senna had 6 wins at the Circuit de Monaco. This data covers Grand Prix results from 1950 to 2024, excluding sprint races.

## 6. What is Alain Prost's record at Silverstone?

`answer` · intent `driver_circuit_record` ✓ · template `driver_circuit_record` · rows 1.0

**gpt-oss-20b**:

Alain Prost started 9 Grand Prix races at Silverstone, winning 5 of them and finishing on the podium 6 times. His average finish was 6.33, with his first appearance in 1981 and his last in 1993. These figures cover Grand Prix data only and exclude sprint races.

**qwen2.5-3b-local**:

Alain Prost had 5 wins and an average finish of 6.33 at Silverstone Circuit from 1981 to 1993. The results are from Grand Prix data only, excluding sprint races. Scope: Grand Prix results from 1950 to 2024, sprint races are not included.

## 7. How many podiums did Lewis Hamilton get at Interlagos before 2020?

`answer` · intent `driver_circuit_record` ✓ · template `driver_circuit_record` · rows 1.0

**gpt-oss-20b**:

Lewis Hamilton had 5 podiums at Interlagos before 2020.  
These figures cover Grand Prix results only and exclude sprint races.

**qwen2.5-3b-local**:

Lewis Hamilton got 5 podiums at Interlagos from 2007 to 2019. The data covers Grand Prix results from 1950 to 2024 and excludes sprint races.

## 8. How many wins did Sebastian Vettel have at Singapore? || And at Monza?

`answer` · intent `driver_circuit_record` ✓ · template `driver_circuit_record` · rows 1.0

**gpt-oss-20b**:

Sebastian Vettel started 16 races at the Autodromo Nazionale di Monza, winning 3 of them and finishing on the podium 6 times. His average finish was 8.63, with his first start there in 2007 and his last in 2022. These figures cover Grand Prix data only and exclude sprint races.

**qwen2.5-3b-local**:

At Monza, Sebastian Vettel started 16 times, won 3 times, and had an average finish of 8.63. This data covers Grand Prix results from 2007 to 2022 and excludes sprint races.

## 9. How reliable was McLaren between 1988 and 1991?

`answer` · intent `constructor_performance` ✓ · template `constructor_performance` · rows 1.0

**gpt-oss-20b**:

McLaren entered 128 races from 1988 to 1991, scoring 600.0 points. They secured 39 wins and 79 podiums, finishing 92 races. Their finish rate was 71.9 %. These figures cover all classified finishes (status ‘Finished’ or ‘+N Laps’) and exclude any non‑classified results.

**qwen2.5-3b-local**:

The McLaren team had a strong year between 1988 and 1991, with 600 points scored in total. They won 39 races and had 79 podium finishes. The data covers finish rates of classified results, excluding non-classified finishes like retirements or DNFs. Scope: Results are for classified finishes only, excluding non-completed races or those that ended due to technical issues.

## 10. How many wins did Mercedes get from 2014 to 2016?

`answer` · intent `constructor_performance` ✓ · template `constructor_performance` · rows 1.0

**gpt-oss-20b**:

Mercedes secured 51 wins from 2014 to 2016.  
These figures cover classified finishes, counting results with status “Finished” or “+N Laps” as finishes.

**qwen2.5-3b-local**:

Mercedes had 51 wins from 2014 to 2016. This data covers points, podiums, finishes, and includes only classified finishes. The scope is finish rate counts results with status 'Finished' or '+N Laps' as classified.

## 11. How many points did Renault score between 2005 and 2006?

`answer` · intent `constructor_performance` ✓ · template `constructor_performance` · rows 1.0

**gpt-oss-20b**:

Renault scored 397.0 points between 2005 and 2006.  
These figures cover all classified finishes (status ‘Finished’ or ‘+N Laps’) and exclude any other race outcomes.

**qwen2.5-3b-local**:

The Renault team scored 397.0 points between 2005 and 2006. This includes 16 wins and 37 podium finishes. The scope of these points is from classified finishes ('Finished' or '+N Laps') only, excluding non-classified results.

## 12. How reliable was Ferrari between 2000 and 2004? || And Williams?

`answer` · intent `constructor_performance` ✓ · template `constructor_performance` · rows 1.0

**gpt-oss-20b**:

Williams entered 170 cars between 2000 and 2004, scored 440.0 points, achieved 10 wins and 41 podiums, and finished 111 races, giving a finish rate of 65.3 %.  

These figures cover classified finishes (status ‘Finished’ or ‘+N Laps’) and exclude any other race outcomes.

**qwen2.5-3b-local**:

The Williams constructor had 10 wins, 41 podiums, and 111 finishes between 2000 and 2004. Their finish rate was 65.3%. This data covers Grand Prix results only and excludes sprint races.

## 13. Who finished ahead more often, Hamilton or Rosberg at Mercedes?

`clarify` · intent `head_to_head` ✓ · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

'Hamilton' matches more than one driver: did you mean Lewis Hamilton (2007–2024) or Duncan Hamilton (1951–1953)?

**qwen2.5-3b-local** (API error, fallback shown):

'Hamilton' matches more than one driver: did you mean Lewis Hamilton (2007–2024) or Duncan Hamilton (1951–1953)?

## 14. Senna vs Prost in 1989

`clarify` · intent `head_to_head` ✓ · template `head_to_head` · rows nan

**gpt-oss-20b** (API error, fallback shown):

Which driver should I compare them with?

**qwen2.5-3b-local** (API error, fallback shown):

Which driver should I compare them with?

## 15. How often did Leclerc beat Sainz when they were teammates at Ferrari up to 2022?

`answer` · intent `head_to_head` ✓ · template `head_to_head` · rows 1.0

**gpt-oss-20b**:

Charles Leclerc beat Carlos Sainz 27 times when they were teammates at Ferrari up to 2022. The data shows 44 races where both drove for Ferrari, with Leclerc ahead in 27 of those and Sainz ahead in 17. These figures cover only races where both drivers had a result for Ferrari and include all finishing positions, even retirements.

**qwen2.5-3b-local**:

In 2021 and 2022, Charles Leclerc beat Carlos Sainz 27 times, and Sainz beat Leclerc 17 times when they were teammates at Ferrari. This covers all races where both drove for Ferrari up to 2022. The retrieved data is sufficient for this question.

## 16. Compare Mika Häkkinen and David Coulthard at McLaren

`answer` · intent `head_to_head` ✓ · template `head_to_head` · rows 1.0

**gpt-oss-20b**:

Mika Häkkinen and David Coulthard were teammates at McLaren from 1996 to 2001, racing together in 99 shared races. In those meetings Häkkinen finished ahead 55 times, while Coulthard was ahead 44 times. The data covers only races where both drivers have a result for McLaren, including retirements in the finishing order.

**qwen2.5-3b-local**:

Mika Häkkinen and David Coulthard drove for McLaren together for 99 races from 1996 to 2001. They were teammates for all these races. In total, they finished 99 races together. Mika was ahead 55 times, and David 44 times. The scope of these results covers only races where both drivers had a result and when they were driving for McLaren.

## 17. Who won the 2008 Brazilian Grand Prix?

`answer` · intent `race_circuit_facts` ✓ · template `race_podium` · rows 3.0

**gpt-oss-20b**:

Felipe Massa won the 2008 Brazilian Grand Prix. The retrieved data covers Grand Prix results only and excludes sprint races.

**qwen2.5-3b-local**:

The 2008 Brazilian Grand Prix was won by Felipe Massa in 1st position. No information was found about Fernando Alonso or Kimi Räikkönen's finishes in this race. Scope: Grand Prix results only; sprint races are not included.

## 18. Who was on the podium at the 2012 European Grand Prix?

`answer` · intent `race_circuit_facts` ✓ · template `race_podium` · rows 3.0

**gpt-oss-20b**:

The podium at the 2012 European Grand Prix was:

1. Fernando Alonso – Ferrari  
2. Kimi Räikkönen – Lotus F1  
3. Michael Schumacher – Mercedes  

These figures come from Grand Prix data in the knowledge graph for seasons 1950‑2024 and do not include sprint races.

**qwen2.5-3b-local**:

At the 2012 European Grand Prix, the podium positions were:
1st: Fernando Alonso (Ferrari)
2nd: Kimi Räikkönen (Lotus F1)
3rd: Michael Schumacher (Mercedes)

Scope: Grand Prix data held in the knowledge graph (seasons 1950 to 2024); sprint races are not included.

## 19. Where is Spa-Francorchamps and how many races were held there?

`answer` · intent `race_circuit_facts` ✓ · template `circuit_facts` · rows 1.0

**gpt-oss-20b**:

Spa‑Francorchamps is located in Spa, Belgium. According to the data, 57 races have been held there, from its first year in 1950 up to 2024, all of which were the Belgian Grand Prix.  

These figures cover Grand Prix events only and do not include sprint races.

**qwen2.5-3b-local**:

Spa-Francorchamps is located in Spa, Belgium. A total of 57 races have been held there, from 1950 to 2024. The scope of this data is Grand Prix results only, excluding sprint races.

## 20. Who won the 1998 Belgian Grand Prix? || And in 2000?

`answer` · intent `race_circuit_facts` ✓ · template `race_podium` · rows 3.0

**gpt-oss-20b**:

Mika Häkkinen finished first, Michael Schumacher second and Ralf Schumacher third at the 2000 Belgian Grand Prix. These figures come from Grand Prix results only and do not include sprint races.

**qwen2.5-3b-local**:

In 2000, the Belgian Grand Prix saw Mika Häkkinen in 1st place, Michael Schumacher in 2nd, and Ralf Schumacher in 3rd. The data covers Grand Prix results from 1950 to 2024 and excludes sprint races.

## 21. Which driver gained the most places from the grid at Interlagos in 2019?

`answer` · intent `qualifying_grid` ✓ · template `grid_gains_in_race` · rows 5.0

**gpt-oss-20b**:

Carlos Sainz gained the most places from the grid at Interlagos in 2019, moving from 20th to 3rd for a total of 17 places. The retrieved data covers classified finishers only and excludes pit‑lane starts (grid 0).

**qwen2.5-3b-local**:

The driver who gained the most places from the grid at Interlagos in 2019 was Carlos Sainz, who started in 20th position and finished in 3rd, gaining 17 places. This is the only qualifying grid gain in the results provided. The retrieved data covers classified finishers only and excludes pit-lane starts.

## 22. How many pole positions did Lewis Hamilton get in 2016?

`answer` · intent `qualifying_grid` ✓ · template `driver_qualifying_record` · rows 1.0

**gpt-oss-20b**:

Lewis Hamilton secured 12 pole positions in 2016.  
These figures cover official qualifying sessions from 1994 onward and include only pole‑position counts, not other qualifying metrics.

**qwen2.5-3b-local**:

In 2016, Lewis Hamilton got 12 pole positions. The results data only covers his qualifying sessions from 1994 to 2016. Pole positions from before 2006 are not included as Q3 data was not available then. Scope: qualifying data from 1994 to 2016, excluding stationary pit stop times.

## 23. How many pole positions did Sebastian Vettel get in 2011? || And in 2013?

`answer` · intent `qualifying_grid` ✓ · template `driver_qualifying_record` · rows 1.0

**gpt-oss-20b**:

Sebastian Vettel took part in 19 qualifying sessions in 2013, earning 9 pole positions and appearing in Q3 18 times. His average qualifying position that year was 2.05.  

Scope: The figures cover official qualifying sessions from 1994 onward, with Q3 data only available from 2006.

**qwen2.5-3b-local**:

In 2013, Sebastian Vettel had 9 pole positions and appeared in Q3 18 times. This data covers his qualifying sessions from 2013 only.

## 24. How many times did Daniel Ricciardo reach Q3 between 2014 and 2018?

`answer` · intent `qualifying_grid` ✓ · template `driver_qualifying_record` · rows 1.0

**gpt-oss-20b**:

Daniel Ricciardo reached Q3 89 times between 2014 and 2018. The retrieved data covers qualifying sessions from 1994 onward, with Q3 only existing from 2006, so any appearances before that are zero.

**qwen2.5-3b-local**:

Daniel Ricciardo reached Q3 89 times between 2014 and 2018. The results show 89 appearances in Q3, with no Q3 appearances before 2006. This data covers qualifying sessions from 1994 to 2018, excluding any before 2006.

## 25. What was the fastest pit stop at the 2019 Brazilian Grand Prix?

`answer` · intent `pit_stops` ✓ · template `fastest_pit_stops` · rows 5.0

**gpt-oss-20b**:

The quickest pit‑lane time recorded at the 2019 Brazilian Grand Prix was 22.441 seconds by George Russell on lap 66. The data shows no other stop faster than that, so Russell’s 22.441‑second stop is the fastest among the entries returned.  

These figures cover pit‑lane times from entry to exit and do not include stationary time.

**qwen2.5-3b-local**:

The fastest pit stop at the 2019 Brazilian Grand Prix was made by George Russell on lap 66, stopping for 22.441 seconds. Max Verstappen had the second fastest stop on lap 54, also for 22.593 seconds. The results are from the pit lane time from entry to exit, not including the stationary time. The data covers pit stop times from 2011 and is incomplete, only returning the first 5 rows. Scope: Pit-lane time from entry to exit, not the stationary time; pit stop data exists from 2011.

## 26. How many stops per race did Max Verstappen make in 2021?

`answer` · intent `pit_stops` ✓ · template `stops_per_driver` · rows 1.0

**gpt-oss-20b**:

Max Verstappen averaged 2.15 pit stops per race in 2021, based on data from 20 races that had stop information. The highest number of stops he made in a single race that season was five. These figures come from pit‑stop records that have been available since 2011.

**qwen2.5-3b-local**:

In 2021, Max Verstappen made an average of 2.15 pit stops per race. He had a maximum of 5 stops. The data covers pit stop data from 2011.

## 27. Who had the quickest pit stops at the 2022 Dutch Grand Prix?

`answer` · intent `pit_stops` ✓ · template `fastest_pit_stops` · rows 5.0

**gpt-oss-20b**:

Pierre Gasly had the quickest pit stop at the 2022 Dutch Grand Prix, completing his stop in 13.973 seconds. The data covers pit‑lane time from entry to exit and does not include stationary time.

**qwen2.5-3b-local**:

The fastest pit stops at the 2022 Dutch Grand Prix were made by Max Verstappen and Sergio Pérez, who both had a pit stop time of 14.113 seconds on lap 57. The data only includes the first 5 fastest pit stops, so there could be others not listed here. Scope: Pit-lane time from entry to exit, not the stationary time; pit stop data exists from 2011.

## 28. How many pit stops per race did Sebastian Vettel average in 2017?

`answer` · intent `pit_stops` ✓ · template `stops_per_driver` · rows 1.0

**gpt-oss-20b**:

Sebastian Vettel averaged 1.94 pit stops per race in 2017, based on the 18 races that had stop data. The figures come from pit‑stop records that have been available since 2011.

**qwen2.5-3b-local**:

Sebastian Vettel averaged 1.94 pit stops per race in 2017. This data covers pit stop data from 2011.

## 29. Who led the championship points in 1994?

`answer` · intent `season_history` ✓ · template `season_points_leaders` · rows 5.0

**gpt-oss-20b**:

Michael Schumacher led the 1994 championship points with 92.0 points, ahead of Damon Hill’s 91.0. The figures come from the season‑points‑leaders list and cover only Grand Prix points, excluding sprint points and any old dropped‑score rules.

**qwen2.5-3b-local**:

In 1994, Michael Schumacher led the championship points with 92.0, followed by Damon Hill with 91.0. Gerhard Berger had 41 points, Mika Häkkinen 26, and Jean Alesi 24. The data only includes Grand Prix points and doesn't cover sprint races or old scoring rules. This scope leaves out sprint points and old dropped-score systems.

## 30. Which drivers changed teams between 2014 and 2015?

`answer` · intent `season_history` ✓ · template `team_changes` · rows 5.0

**gpt-oss-20b**:

The drivers who switched teams between 2014 and 2015 are:

- Daniil Kvyat – from Toro Rosso to Red Bull  
- Fernando Alonso – from Ferrari to McLaren  
- Marcus Ericsson – from Caterham to Sauber  
- Sebastian Vettel – from Red Bull to Ferrari  
- Will Stevens – from Caterham to Manor Marussia  

These figures cover only drivers who raced in both seasons and list the team names as they appeared in each season.

**qwen2.5-3b-local**:

The context provided does not contain information about drivers changing teams between 2014 and 2015. The results only show team changes for drivers in 2014 and 2015, but not for the transition period. Scope: The data covers team changes for drivers in 2014 and 2015, excluding drivers who raced in only one of the two seasons.

## 31. Who scored the most points in 1976?

`refused` · intent `out_of_scope` ✗ (expected season_history) · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 32. Who led the championship points in 2007? || And in 2008?

`answer` · intent `season_history` ✓ · template `season_points_leaders` · rows 5.0

**gpt-oss-20b**:

In 2008 Lewis Hamilton had 5 wins, Felipe Massa 6 wins, Robert Kubica 1 win, Kimi Räikkönen 2 wins and Fernando Alonso 2 wins.  
These figures are the sum of Grand Prix points and wins only; sprint points and old dropped‑score rules are not included.

**qwen2.5-3b-local**:

In 2008, Lewis Hamilton topped the points table with 98.0 points and 5 wins. Felipe Massa was second with 97.0 points and 6 wins. Robert Kubica had 75 points and 1 win. Kimi Räikkönen and Fernando Alonso both had 75 points but only Räikkönen claimed 2 wins. These figures are from the sum of Grand Prix points in the graph, excluding sprint points and old scoring rules. The scope covers Grand Prix results only and does not include sprint races.

## 33. What tyre compound did Vettel start on at Suzuka in 2019?

`refused` · intent `out_of_scope` ✓ · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

The knowledge graph has no data on that topic. I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

The knowledge graph has no data on that topic. I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 34. Who won the 2022 NBA Finals?

`refused` · intent `out_of_scope` ✓ · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 35. What is the tallest mountain in the world?

`refused` · intent `out_of_scope` ✓ · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 36. How much was Lewis Hamilton's salary in 2020?

`refused` · intent `out_of_scope` ✓ · template `None` · rows nan

**gpt-oss-20b** (API error, fallback shown):

The knowledge graph has no data on that topic. I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

**qwen2.5-3b-local** (API error, fallback shown):

The knowledge graph has no data on that topic. I can only answer questions about Formula 1 race results held in the knowledge graph (drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).

## 37. How many wins did Niki Lauda get in 1975?

`answer` · intent `driver_season_stats` ✓ · template `driver_season_stats` · rows 1.0

**gpt-oss-20b**:

Niki Lauda won 5 races in 1975.  
These figures cover Grand Prix results in the knowledge graph only; sprint races are not included.

**qwen2.5-3b-local**:

In 1975, Niki Lauda had 5 wins out of 14 races. The results don't provide information about his fastest pit stop or the tyres used. These figures are from Grand Prix results only and exclude sprint races.

## 38. How many wins did Jim Clark have at Silverstone?

`answer` · intent `driver_circuit_record` ✓ · template `driver_circuit_record` · rows 1.0

**gpt-oss-20b**:

Jim Clark won 3 races at Silverstone.  
These figures cover Grand Prix data held in the knowledge graph (seasons 1950 to 2024) and do not include sprint races.

**qwen2.5-3b-local**:

Jim Clark had 3 wins at Silverstone Circuit. This data covers Grand Prix results from 1950 to 2024 and excludes sprint races.

## 39. How many wins did Lotus get from 1963 to 1968?

`no_data` · intent `constructor_performance` ✓ · template `constructor_performance` · rows 0.0

**gpt-oss-20b** (API error, fallback shown):

The knowledge graph has no data for that question.

**qwen2.5-3b-local** (API error, fallback shown):

The knowledge graph has no data for that question.

## 40. Which drivers changed teams between 1995 and 1996?

`answer` · intent `season_history` ✓ · template `team_changes` · rows 12.0

**gpt-oss-20b**:

The drivers who switched teams between 1995 and 1996 were:

- Andrea Montermini – from Pacific to Forti  
- David Coulthard – from Williams to McLaren  
- Eddie Irvine – from Jordan to Ferrari  
- Gerhard Berger – from Ferrari to Benetton  
- Giovanni Lavaggi – from Pacific to Minardi  
- Jean Alesi – from Ferrari to Benetton  
- Johnny Herbert – from Benetton to Sauber  
- Jos Verstappen – from Simtek to Footwork  
- Luca Badoer – from Minardi to Forti  
- Martin Brundle – from Ligier to Jordan  
- Michael Schumacher – from Benetton to Ferrari  
- Pedro Diniz – from Forti to Ligier  

These figures cover team changes for drivers who raced in both seasons and exclude any driver who competed in only one of the two years.

**qwen2.5-3b-local**:

The context provided lists several drivers who changed teams between 1995 and 1996. Here are some examples: Andrea Montermini moved from Pacific to Forti, David Coulthard from Williams to McLaren, Eddie Irvine from Jordan to Ferrari, and many others. This data covers only the teams and does not include any other details like race results or individual statistics. Scope: The data covers only team changes and excludes other aspects like race results or driver statistics.
