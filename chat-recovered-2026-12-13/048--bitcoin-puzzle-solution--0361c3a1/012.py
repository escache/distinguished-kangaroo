# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin Puzzle Solution
# Conversation ID: 0361c3a1-42f4-485b-9f3a-c908e2040589
# Created: 2024-05-25T05:39:34.440770+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/1332--bitcoin-puzzle-solution--0361c3a1-42f4-485b-9f3a-c908e2040589/018.py  SHA256: 3efddcc32ccf2c339e854b5d0015ec9d8db10cecc152b89fde245672612353ea
from sklearn.model_selection import GridSearchCV

# Define the parameter grid
param_grid = {
    'n_estimators': [50, 100, 200],
    'learning_rate': [0.01, 0.1, 0.2],
    'max_depth': [3, 5, 7]
}

# Initialize the Gradient Boosting Regressor
gbr = GradientBoostingRegressor(random_state=42)

# Initialize GridSearchCV
grid_search = GridSearchCV(estimator=gbr, param_grid=param_grid, cv=3, scoring='neg_mean_squared_error', n_jobs=-1)

# Fit the model
grid_search.fit(indices, keys)

# Get the best parameters
best_params = grid_search.best_params_

# Train the model with the best parameters
best_gbr_model = GradientBoostingRegressor(**best_params, random_state=42)
best_gbr_model.fit(indices, keys)

# Predict the next key for index 66
predicted_key_best_gbr = best_gbr_model.predict(next_index)[0]
predicted_key_hex_best_gbr = hex(int(predicted_key_best_gbr))

# Evaluate the model
predicted_keys_best_gbr = best_gbr_model.predict(indices)
residuals_best_gbr = keys - predicted_keys_best_gbr
mae_best_gbr = np.mean(np.abs(residuals_best_gbr))
mse_best_gbr = np.mean(residuals_best_gbr ** 2)

# Plot the actual vs predicted keys
plt.figure(figsize=(12, 6))
plt.plot(indices, keys, 'bo', label='Actual Keys')
plt.plot(indices, predicted_keys_best_gbr, 'r-', label='Predicted Keys (Tuned Gradient Boosting)')
plt.axvline(x=64, color='g', linestyle='--', label='Index 64')
plt.title('Actual vs Predicted Keys (Tuned Gradient Boosting Model)')
plt.xlabel('Index')
plt.ylabel('Key (Hex)')
plt.legend()
plt.grid(True)
plt.show()

best_params, mae_best_gbr, mse_best_gbr, predicted_key_hex_best_gbr
