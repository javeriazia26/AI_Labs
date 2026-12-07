
# Charles Leclerc Podium Prediction Model

## Overview

The **Charles Leclerc Podium Prediction Model** is a Formula 1 prediction project that uses historical racing data and artificial intelligence techniques to predict whether Charles Leclerc will achieve a podium finish (Top 3) in a Grand Prix.

The project explores two approaches:

1. **Machine Learning:** A Decision Tree classification model developed in Altair AI Studio to identify patterns in historical race performance.
2. **Knowledge-Based System:** A Prolog implementation that uses facts, logical conditions, and predefined rules to predict podium outcomes.

The main objective is to investigate how starting position, recent race performance, circuit history, and Ferrari's performance can influence a driver's chances of finishing on the podium.

## Project Objectives

- Analyze Charles Leclerc's historical Formula 1 performance.
- Identify patterns between starting position and podium finishes.
- Examine performance across the previous five races.
- Consider circuit-specific podium history.
- Analyze Ferrari's recent constructor performance.
- Develop a Decision Tree classification model.
- Evaluate the model using accuracy, precision, and recall.
- Apply four-fold cross-validation.
- Implement a separate knowledge-based prediction system using Prolog.

## Dataset and Sources

The historical Formula 1 dataset was imported from **F1DB (Formula 1 Database)**, an open-source project hosted on GitHub.

The collected racing information was also cross-checked against **RacingNews365**, particularly Charles Leclerc's race results, starting positions, and historical statistics.

### Data Sources

| Source | Purpose |
|---|---|
| [F1DB – GitHub](https://github.com/f1db/f1db) | Original historical Formula 1 dataset. |
| [RacingNews365](https://racingnews365.com/drivers/charles-leclerc/results/2026) | Verification of Charles Leclerc's race results and starting positions. |
| [RacingNews365 Statistics](https://racingnews365.com/drivers/charles-leclerc/statistics) | Cross-checking driver statistics and historical podium records. |

**Dataset coverage:** 2019–2026.

Each record represents an individual Grand Prix and contains information about Leclerc's previous performances, starting position, circuit history, and Ferrari's performance.

## Dataset Features

The dataset contains the following attributes:

| Feature | Description |
|---|---|
| Season | Formula 1 season year. |
| Round | Race number within the season. |
| Grand_Prix | Name of the Grand Prix. |
| Prev_Race_Position | Leclerc's finishing position in the previous race. |
| Prev_2_Race_Position | Leclerc's finishing position two races earlier. |
| Last_5_Race_Avg | Average finishing position across the previous five races. |
| Last_5_Podiums | Number of podium finishes in the previous five races. |
| Last_5_DNF | Number of Did Not Finish results in the previous five races. |
| Circuit_Podium_History | Historical podium performance at the current circuit/track. |
| Starting_Position | Leclerc's starting grid position. |
| Ferrari_Constructor_Position | Ferrari's position in the constructor championship. |
| Ferrari_Last_5_Podiums | Number of podium finishes achieved by Ferrari across the previous five races. |
| Podium | Target variable representing the race outcome. |

### Target Variable

The project uses binary classification.

| Value | Meaning |
|---|---|
| 1 | Podium finish (Top 3) |
| 0 | No podium finish |

The model predicts one of these two outcomes based on the selected input features.

## Data Preprocessing

Before training the model, the dataset went through several preparation steps.

### 1. Data Verification

Historical race information was imported from F1DB and cross-checked against RacingNews365 to improve the reliability of the collected records.

### 2. Duplicate Removal

Duplicate records were removed using the Remove Duplicates operator in Altair AI Studio.

This step helped prevent repeated records from unnecessarily influencing the model.

### 3. Feature Preparation

Relevant racing attributes were selected for prediction, and two labels were removed as part of the project's preprocessing and feature-selection process.

### 4. Class Balancing

The original dataset contained an unequal distribution of podium and non-podium outcomes.

To address class imbalance, the training dataset was balanced to contain:

| Class | Training Records |
|---|---:|
| Podium (1) | 56 |
| No Podium (0) | 56 |
| **Total** | **112** |

This provided an equal number of examples for both classes during training.

**Testing:** The complete original dataset was used for testing rather than applying the balanced 56/56 distribution to the testing data.

This allowed the model to be evaluated using the original class distribution.

## Machine Learning Model

### Decision Tree Classification

A Decision Tree classifier was developed using Altair AI Studio.

A Decision Tree makes predictions by dividing data into smaller groups based on feature conditions.

Each internal node represents a condition, each branch represents an outcome of that condition, and each leaf node represents a predicted class.

For example, the model can examine:

- Whether the starting position is favorable.
- Whether recent race performance is strong.
- Whether Leclerc has a history of podium finishes at the circuit.
- Whether Ferrari has achieved podiums in recent races.
- Whether the current championship round satisfies a particular condition.

The model learns decision patterns from the training dataset and uses them to classify race outcomes.

### Decision Tree Structure

The resulting Decision Tree uses conditions involving:

- Starting_Position
- Last_5_Race_Avg
- Circuit_Podium_History
- Ferrari_Last_5_Podiums
- Round

These conditions form different decision paths that lead to either a podium or a non-podium prediction.

## Model Evaluation

The Decision Tree was evaluated using three primary performance metrics:

### Accuracy

Accuracy measures the percentage of total predictions that were correct.

### Precision

Precision measures how many predicted podium results were actually podium finishes.

### Recall

Recall measures how many actual podium finishes were correctly identified by the model.

### 1. Trained Model Results

The following results were obtained from the trained model in Altair AI Studio.

| Metric | Result |
|---|---:|
| Accuracy | 64.71% |
| Precision (Podium Class) | 60.87% |
| Recall (Podium Class) | 82.35% |

### 2. Tested Model Results

The model was subsequently evaluated against the original testing dataset.

| Metric | Result |
|---|---:|
| Accuracy | 72.15% |
| Precision (Podium Class) | 54.44% |
| Recall (Podium Class) | 80.00% |

These results show how the model performed when evaluated against the original class distribution.

## Cross-Validation

Four-fold cross-validation was also performed to evaluate the Decision Tree across multiple data splits.

Cross-validation divides the dataset into several folds. In each iteration, one fold is used for validation while the remaining folds are used for training.

This process is repeated until each fold has been used for validation.

For this project:

**Number of folds (N) = 4**

### Four-Fold Evaluation Results

| Metric | Result |
|---|---:|
| Average Accuracy | 75.00% |
| Precision (Podium Class) | 71.78% |
| Recall (Podium Class) | 82.14% |

The four-fold evaluation provides an additional assessment of the model's performance across different data splits.

## Knowledge-Based System (Prolog)

Alongside the machine learning model, a separate knowledge-based prediction system was developed using Prolog.

Unlike the Decision Tree, which learns patterns from training data, the Prolog system uses manually defined facts and logical rules to make predictions.

### 1. Knowledge Base Facts

Facts represent the available information about a particular race.

Example:

```prolog
starting_position(1).
last_5_race_avg(5).
cricket_podium_history(5).
ferrari_las_5_pod(3).
round(3).
```

These facts describe:

- Starting position: 1
- Previous five-race average: 5
- Circuit podium history: 5
- Ferrari's last five podiums: 3
- Current championship round: 3

### 2. Prediction Rules

The rules define the conditions under which the system predicts a podium or no podium.

**Rule 1: Favorable Starting Position**

```prolog
podium(yes) :-
    starting_position(Start_pos),
    Start_pos =< 1.5.
```

This rule predicts a podium when the starting position is 1 or better according to the defined threshold.

**Rule 2: Poor Starting Position and Recent Performance**

```prolog
podium(no) :-
    starting_position(Start_pos),
    last_5_race_avg(Last_5_avg),
    Start_pos > 4.5,
    Last_5_avg > 4.5.
```

This rule predicts no podium when both the starting position and previous five-race average are greater than 4.5.

**Rule 3: Poor Starting Position but Better Recent Performance**

```prolog
podium(yes) :-
    starting_position(Start_pos),
    last_5_race_avg(Last_5_avg),
    Start_pos > 4.5,
    Last_5_avg =< 4.5.
```

This rule predicts a podium when the starting position is relatively poor but recent performance is better.

**Additional Rules**

Other rules consider combinations of:

- Starting position.
- Circuit podium history.
- Ferrari's recent podium performance.
- Current championship round.

Together, these conditions determine the final prediction.

### 3. Prolog Query

The following query asks Prolog to evaluate the knowledge base:

```prolog
podium(X).
```

Prolog checks the available facts and rules and returns the matching result.

Possible outputs:

```prolog
X = yes.
```

or

```prolog
X = no.
```

With the example facts provided above, the expected result is:

```prolog
X = yes.
```

This is because the starting position is 1, satisfying the first podium rule.

## Project Workflow

The project follows two separate prediction workflows.

### Machine Learning Workflow

1. Import historical Formula 1 data from F1DB.
2. Cross-check relevant information using RacingNews365.
3. Remove duplicate records.
4. Prepare the dataset and select relevant features.
5. Balance the training classes to 56 podium and 56 non-podium records.
6. Develop the Decision Tree classifier in Altair AI Studio.
7. Evaluate the trained model.
8. Test the model using the original dataset.
9. Perform four-fold cross-validation.
10. Analyze the accuracy, precision, and recall results.

### Knowledge-Based Workflow

1. Define the racing-related facts.
2. Create logical rules using Prolog.
3. Load the knowledge base.
4. Execute the `podium(X)` query.
5. Evaluate the conditions.
6. Return the predicted outcome.

## Tools and Technologies

- **Altair AI Studio:** Data preparation, Decision Tree development, cross-validation, and model evaluation.
- **Prolog:** Knowledge representation, facts, logical rules, and inference.
- **F1DB:** Historical Formula 1 dataset.
- **RacingNews365:** Verification of racing information and driver statistics.
- **CSV:** Dataset storage and preparation.

## Dataset and Sources

The project uses **172 historical race records of Charles Leclerc** covering his Formula 1 career across the seasons included in the dataset.

The original dataset was imported from **F1DB (Formula 1 Database)**, an open-source Formula 1 database hosted on GitHub. The collected race information was also cross-checked using RacingNews365 to verify historical race results, starting positions, and driver performance statistics.

Each record represents an individual Grand Prix and contains information about Leclerc's previous race performance, recent podium results, circuit history, starting position, and Ferrari's constructor performance.

**Dataset size: 172 race records.**

### Data Sources

- [F1DB – GitHub](https://github.com/f1db/f1db) — Original historical Formula 1 data.
- [RacingNews365](https://racingnews365.com/) — Verification of Charles Leclerc's race results and statistics.
  

## Project Limitations

- Formula 1 race outcomes can be affected by unpredictable events such as accidents, weather, safety cars, and mechanical failures.
- Historical performance does not guarantee future results.
- The model uses a limited set of racing-related attributes.
- Class balancing changes the original training distribution.
- The Prolog system depends on manually defined rules and thresholds.
- The Decision Tree's predictions depend on the quality and representativeness of the available dataset.

## Conclusion

This project demonstrates how historical Formula 1 data can be used to develop a podium prediction system through machine learning and knowledge-based reasoning.

The Decision Tree identifies patterns in historical racing performance, while the Prolog implementation applies predefined logical conditions to determine possible podium outcomes.

The project also explores important machine learning concepts, including data preprocessing, duplicate removal, class balancing, classification, performance evaluation, and cross-validation.

By implementing both approaches, the project provides practical experience with data-driven prediction and rule-based artificial intelligence in the context of Formula 1 racing.

## References

- [F1DB – Open Source Formula 1 Database](https://github.com/f1db/f1db)
- [RacingNews365 – Charles Leclerc Race Results](https://racingnews365.com/drivers/charles-leclerc/results/2026)
- [RacingNews365 – Charles Leclerc Statistics](https://racingnews365.com/drivers/charles-leclerc/statistics)
