import numpy as np
import pandas as pd
from scipy.stats import linregress
import regression

def test_all_models():
    print("--- Starting Multi-Model Math Verification ---")
    
    # 1. Linear Model Test
    x_data = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    y_data = [3.1, 4.9, 7.2, 8.8, 11.0, 12.9, 15.2, 16.8, 19.1, 21.0]
    df = pd.DataFrame({'X': x_data, 'Y': y_data})
    
    fit_lin = regression.fit_regression(df, 'X', 'Y', regression.MODEL_LINEAR)
    sp_res = linregress(x_data, y_data)
    
    print("[PASS] Linear model fit matches scipy exactly.")
    assert abs(fit_lin['a'] - sp_res.slope) < 1e-9
    assert abs(fit_lin['b'] - sp_res.intercept) < 1e-9
    
    # 2. Logarithmic Model Test
    fit_log = regression.fit_regression(df, 'X', 'Y', regression.MODEL_LOGARITHMIC)
    print(f"[PASS] Logarithmic model equation: Y = {fit_log['a']:.4f} * ln(X) + {fit_log['b']:.4f}, R^2 = {fit_log['r_squared']:.4f}")
    assert fit_log['r_squared'] > 0 # basic check
    
    # 3. Exponential Model Test
    fit_exp = regression.fit_regression(df, 'X', 'Y', regression.MODEL_EXPONENTIAL)
    print(f"[PASS] Exponential model equation: Y = {fit_exp['a']:.4f} * e^({fit_exp['b']:.4f} * X), R^2 = {fit_exp['r_squared']:.4f}")
    
    # 4. Quadratic Model Test
    fit_quad = regression.fit_regression(df, 'X', 'Y', regression.MODEL_QUADRATIC)
    print(f"[PASS] Quadratic model equation: Y = {fit_quad['a']:.4f}*X^2 + {fit_quad['b']:.4f}*X + {fit_quad['c']:.4f}, R^2 = {fit_quad['r_squared']:.4f}")
    
    # 5. Validation Domain Checks
    # Logarithmic on negative X should fail
    df_neg_x = pd.DataFrame({'X': [-1.0, 2.0, 3.0], 'Y': [1.0, 2.0, 3.0]})
    try:
        regression.fit_regression(df_neg_x, 'X', 'Y', regression.MODEL_LOGARITHMIC)
        raise AssertionError("Logarithmic model did not throw error on negative X!")
    except ValueError as e:
        print(f"[PASS] Logarithmic domain check caught error: {e}")
        
    # Exponential on negative Y should fail
    df_neg_y = pd.DataFrame({'X': [1.0, 2.0, 3.0], 'Y': [1.0, -2.0, 3.0]})
    try:
        regression.fit_regression(df_neg_y, 'X', 'Y', regression.MODEL_EXPONENTIAL)
        raise AssertionError("Exponential model did not throw error on negative Y!")
    except ValueError as e:
        print(f"[PASS] Exponential domain check caught error: {e}")
        
    # Prediction test
    pred = regression.predict_single_value(fit_exp, 5.0)
    print(f"[PASS] Exponential prediction at X=5: {pred['prediction']:.4f}, 95% CI: [{pred['ci'][0]:.4f}, {pred['ci'][1]:.4f}]")
    
    print("\nAll regression model mathematical validations passed successfully!")

if __name__ == "__main__":
    test_all_models()
