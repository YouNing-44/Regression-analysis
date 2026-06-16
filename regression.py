import io
import numpy as np
import pandas as pd
from scipy.stats import t

# Constants for model types
MODEL_LINEAR = 'linear'
MODEL_LOGARITHMIC = 'logarithmic'
MODEL_EXPONENTIAL = 'exponential'
MODEL_POWER = 'power'
MODEL_QUADRATIC = 'quadratic'
MODEL_SPLINE = 'spline'

def parse_input_data(text_data):
    """
    Parses pasted text data into a pandas DataFrame.
    Supports comma, semicolon, tab, or space separation.
    Handles headers if they are non-numeric.
    """
    if not text_data.strip():
        raise ValueError("输入数据为空。请粘贴一些数据。")
    
    try:
        df = pd.read_csv(io.StringIO(text_data), sep=None, engine='python')
    except Exception as e:
        lines = [line.strip() for line in text_data.strip().split('\n') if line.strip()]
        if not lines:
            raise ValueError("未能解析任何行。请确保数据格式正确。")
        
        first_line = lines[0]
        for sep in ['\t', ',', ';']:
            if sep in first_line:
                separator = sep
                break
        else:
            separator = None
            
        data_rows = []
        for line in lines:
            if separator:
                row = [item.strip() for item in line.split(separator)]
            else:
                row = line.split()
            data_rows.append(row)
            
        is_header = False
        first_row = data_rows[0]
        non_numeric_count = sum(1 for item in first_row if not is_float(item))
        if non_numeric_count > len(first_row) / 2:
            is_header = True
            
        if is_header:
            headers = first_row
            body = data_rows[1:]
        else:
            headers = [f"列{i+1}" for i in range(len(first_row))]
            body = data_rows
            
        parsed_body = []
        for row in body:
            parsed_row = []
            for item in row:
                try:
                    parsed_row.append(float(item))
                except ValueError:
                    parsed_row.append(np.nan)
            parsed_body.append(parsed_row)
            
        df = pd.DataFrame(parsed_body, columns=headers)
        
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        
    df = df.dropna(how='all')
    
    if df.empty:
        raise ValueError("没有找到有效的数值数据。")
        
    return df

def is_float(val):
    try:
        float(val)
        return True
    except ValueError:
        return False

def fit_regression(df, x_col, y_col, model_type=MODEL_LINEAR):
    """
    Fits selected regression model.
    Returns statistical metrics and data needed for plotting.
    """
    # Clean data: drop rows containing NaN in either X or Y
    clean_df = df[[x_col, y_col]].dropna()
    
    n = len(clean_df)
    
    # Check minimum point constraints
    min_points = 4 if model_type == MODEL_QUADRATIC else 3
    if n < min_points:
        raise ValueError(
            f"有效数据点太少 (当前有 {n} 个点)。"
            f"{'二次多项式' if model_type == MODEL_QUADRATIC else '当前模型'}回归至少需要 {min_points} 个有效数据点。"
        )
        
    x = clean_df[x_col].values
    y = clean_df[y_col].values
    
    # Validate domains for non-linear models
    if model_type in [MODEL_LOGARITHMIC, MODEL_POWER]:
        if np.any(x <= 0):
            raise ValueError(f"【数学限制】对数和幂函数回归要求自变量 {x_col} 的数值必须全部大于 0（含有 {np.sum(x <= 0)} 个非正数值）。")
            
    if model_type in [MODEL_EXPONENTIAL, MODEL_POWER]:
        if np.any(y <= 0):
            raise ValueError(f"【数学限制】指数和幂函数回归要求因变量 {y_col} 的数值必须全部大于 0（含有 {np.sum(y <= 0)} 个非正数值）。")
            
    # Solve linear transform models (Linear, Log, Exp, Power)
    if model_type not in [MODEL_QUADRATIC, MODEL_SPLINE]:
        # Transform variables
        if model_type == MODEL_LINEAR:
            x_trans = x
            y_trans = y
        elif model_type == MODEL_LOGARITHMIC:
            x_trans = np.log(x)
            y_trans = y
        elif model_type == MODEL_EXPONENTIAL:
            x_trans = x
            y_trans = np.log(y)
        elif model_type == MODEL_POWER:
            x_trans = np.log(x)
            y_trans = np.log(y)
            
        from scipy.stats import linregress
        res = linregress(x_trans, y_trans)
        
        slope_trans = res.slope
        intercept_trans = res.intercept
        r_val_trans = res.rvalue
        p_val_trans = res.pvalue
        se_slope_trans = res.stderr
        se_intercept_trans = res.intercept_stderr
        
        # Back-transform equations and compute predictions in original scale
        if model_type == MODEL_LINEAR:
            a_orig = slope_trans
            b_orig = intercept_trans
            y_pred = a_orig * x + b_orig
        elif model_type == MODEL_LOGARITHMIC:
            a_orig = slope_trans
            b_orig = intercept_trans
            y_pred = a_orig * np.log(x) + b_orig
        elif model_type == MODEL_EXPONENTIAL:
            # ln(Y) = b_trans * X + a_trans => Y = exp(a_trans) * exp(b_trans * X)
            b_orig = slope_trans     # exponent factor
            a_orig = np.exp(intercept_trans) # multiplier coefficient
            y_pred = a_orig * np.exp(b_orig * x)
        elif model_type == MODEL_POWER:
            # ln(Y) = b_trans * ln(X) + a_trans => Y = exp(a_trans) * X^(b_trans)
            b_orig = slope_trans     # exponent power
            a_orig = np.exp(intercept_trans) # multiplier coefficient
            y_pred = a_orig * (x ** b_orig)
            
        # Stats in transformed space
        df_err = n - 2
        t_crit = t.ppf(0.975, df_err)
        
        # Coefficient intervals in transformed space
        slope_trans_ci = (slope_trans - t_crit * se_slope_trans, slope_trans + t_crit * se_slope_trans)
        intercept_trans_ci = (intercept_trans - t_crit * se_intercept_trans, intercept_trans + t_crit * se_intercept_trans)
        
        # Back-transformed coefficients intervals
        if model_type == MODEL_LINEAR:
            a_ci = slope_trans_ci
            b_ci = intercept_trans_ci
        elif model_type == MODEL_LOGARITHMIC:
            a_ci = slope_trans_ci
            b_ci = intercept_trans_ci
        elif model_type == MODEL_EXPONENTIAL:
            # a = exp(a_trans), b = b_trans
            a_ci = (np.exp(intercept_trans_ci[0]), np.exp(intercept_trans_ci[1]))
            b_ci = slope_trans_ci
        elif model_type == MODEL_POWER:
            # a = exp(a_trans), b = b_trans
            a_ci = (np.exp(intercept_trans_ci[0]), np.exp(intercept_trans_ci[1]))
            b_ci = slope_trans_ci
            
        x_trans_mean = np.mean(x_trans)
        ss_x_trans = np.sum((x_trans - x_trans_mean) ** 2)
        
        # Transformed residuals standard error s'
        residuals_trans = y_trans - (slope_trans * x_trans + intercept_trans)
        s_err_trans = np.sqrt(np.sum(residuals_trans ** 2) / df_err)
        
        # Parameters dictionary for packaging
        param_dict = {
            'model_type': model_type,
            'n': n,
            'df_err': df_err,
            'p_value': p_val_trans,
            't_crit': t_crit,
            'x_data': x,
            'y_data': y,
            'y_pred': y_pred,
            'residuals': y - y_pred,
            'x_trans': x_trans,
            'y_trans': y_trans,
            'x_trans_mean': x_trans_mean,
            'ss_x_trans': ss_x_trans,
            's_err_trans': s_err_trans,
            'slope_trans': slope_trans,
            'intercept_trans': intercept_trans,
            'se_slope_trans': se_slope_trans,
            'se_intercept_trans': se_intercept_trans,
            't_slope_trans': slope_trans / se_slope_trans if se_slope_trans > 0 else 0,
            't_intercept_trans': intercept_trans / se_intercept_trans if se_intercept_trans > 0 else 0,
            'a': a_orig,
            'b': b_orig,
            'a_ci': a_ci,
            'b_ci': b_ci
        }
        
    elif model_type == MODEL_SPLINE:
        # Sort values by x
        sort_idx = np.argsort(x)
        x = x[sort_idx]
        y = y[sort_idx]
        
        # Check uniqueness of x
        if len(np.unique(x)) < len(x):
            raise ValueError(f"【数学限制】三次样条插值要求自变量 {x_col} 的数值必须全部唯一（不能含有重复的 X 值）。")
            
        from scipy.interpolate import CubicSpline
        cs = CubicSpline(x, y, bc_type='natural')
        y_pred = cs(x)
        residuals = y - y_pred
        
        param_dict = {
            'model_type': MODEL_SPLINE,
            'n': n,
            'df_err': n,
            'p_value': 0.0,
            't_crit': 0.0,
            'x_data': x,
            'y_data': y,
            'y_pred': y_pred,
            'residuals': residuals,
            'cs': cs,
            'a': 0.0,
            'b': 0.0,
            'a_ci': (0.0, 0.0),
            'b_ci': (0.0, 0.0)
        }
        
    else:
        # Solve Quadratic Model: Y = aX^2 + bX + c
        # Fits design matrix [x^2, x, 1]
        coeffs, cov = np.polyfit(x, y, 2, cov=True)
        a_quad, b_quad, c_quad = coeffs
        
        df_err = n - 3
        t_crit = t.ppf(0.975, df_err)
        
        se_a = np.sqrt(cov[0, 0]) if cov is not None else 0
        se_b = np.sqrt(cov[1, 1]) if cov is not None else 0
        se_c = np.sqrt(cov[2, 2]) if cov is not None else 0
        
        t_stat_a = a_quad / se_a if se_a > 0 else 0
        t_stat_b = b_quad / se_b if se_b > 0 else 0
        t_stat_c = c_quad / se_c if se_c > 0 else 0
        
        # p-values for each coefficient
        p_val_a = 2 * (1 - t.cdf(abs(t_stat_a), df_err))
        p_val_b = 2 * (1 - t.cdf(abs(t_stat_b), df_err))
        p_val_c = 2 * (1 - t.cdf(abs(t_stat_c), df_err))
        
        a_ci = (a_quad - t_crit * se_a, a_quad + t_crit * se_a)
        b_ci = (b_quad - t_crit * se_b, b_quad + t_crit * se_b)
        c_ci = (c_quad - t_crit * se_c, c_quad + t_crit * se_c)
        
        y_pred = a_quad * (x**2) + b_quad * x + c_quad
        
        # Overall F-statistic and its p-value approximation
        # For simplicity, statsmodels OLS uses ANOVA. We focus on coefficient-level significance.
        # Use slope p-value (lowest of a and b) to represent the model significance in summary cards.
        overall_p_val = min(p_val_a, p_val_b)
        
        param_dict = {
            'model_type': MODEL_QUADRATIC,
            'n': n,
            'df_err': df_err,
            'p_value': overall_p_val,
            'p_value_a': p_val_a,
            'p_value_b': p_val_b,
            'p_value_c': p_val_c,
            't_crit': t_crit,
            'x_data': x,
            'y_data': y,
            'y_pred': y_pred,
            'residuals': y - y_pred,
            'a': a_quad,
            'b': b_quad,
            'c': c_quad,
            'se_a': se_a,
            'se_b': se_b,
            'se_c': se_c,
            't_a': t_stat_a,
            't_b': t_stat_b,
            't_c': t_stat_c,
            'a_ci': a_ci,
            'b_ci': b_ci,
            'c_ci': c_ci,
            'cov_matrix': cov
        }
        
    # =========================================================================
    # COMMON STATS IN ORIGINAL SCALE (FOR COMPARATIVE ANALYSIS)
    # =========================================================================
    residuals = param_dict['residuals']
    ss_res = np.sum(residuals ** 2)
    y_mean = np.mean(y)
    ss_tot = np.sum((y - y_mean) ** 2)
    
    r_sq = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
    
    # Degrees of freedom for parameters (linear/log/exp/power = 2, quadratic = 3)
    p_num = 3 if model_type == MODEL_QUADRATIC else 2
    
    # Residual Standard Error in original scale
    s_err = np.sqrt(ss_res / (n - p_num)) if n > p_num else 0
    
    if n > p_num and ss_tot > 0:
        adj_r_sq = 1 - (1 - r_sq) * (n - 1) / (n - p_num)
    else:
        adj_r_sq = r_sq
        
    mse = ss_res / n
    rmse = np.sqrt(mse)
    mae = np.mean(np.abs(residuals))
    
    # Calculate Pearson r (if transformed linear, use that; otherwise calculate directly)
    if model_type == MODEL_LINEAR:
        r_val = param_dict['slope_trans'] * (np.std(x) / np.std(y)) # Pearson r
    else:
        # Standard Pearson r between X and Y directly for summary card
        r_val = np.corrcoef(x, y)[0, 1] if len(x) > 1 else 0
        
    param_dict.update({
        'r_value': r_val,
        'r_squared': r_sq,
        'adj_r_squared': adj_r_sq,
        'mse': mse,
        'rmse': rmse,
        'mae': mae,
        's_err': s_err
    })
    
    return param_dict

def calculate_confidence_bands(fit_results, x_grid, confidence_level=0.95):
    """
    Calculates confidence and prediction intervals over a grid of X values.
    Returns: y_fit, ci_lower, ci_upper, pi_lower, pi_upper
    """
    model_type = fit_results['model_type']
    
    if model_type == MODEL_SPLINE:
        cs = fit_results['cs']
        y_fit = cs(x_grid)
        return y_fit, y_fit, y_fit, y_fit, y_fit
        
    n = fit_results['n']
    df_err = fit_results['df_err']
    s_err = fit_results['s_err']
    
    alpha = 1 - confidence_level
    t_crit = t.ppf(1 - alpha/2, df_err)
    
    if model_type != MODEL_QUADRATIC:
        # Map x_grid to transformed space
        if model_type == MODEL_LINEAR:
            x_grid_trans = x_grid
        elif model_type == MODEL_LOGARITHMIC:
            x_grid_trans = np.log(x_grid)
        elif model_type == MODEL_EXPONENTIAL:
            x_grid_trans = x_grid
        elif model_type == MODEL_POWER:
            x_grid_trans = np.log(x_grid)
            
        slope_trans = fit_results['slope_trans']
        intercept_trans = fit_results['intercept_trans']
        x_trans_mean = fit_results['x_trans_mean']
        ss_x_trans = fit_results['ss_x_trans']
        s_err_trans = fit_results['s_err_trans']
        
        # Calculate fit in transformed space
        y_grid_trans = slope_trans * x_grid_trans + intercept_trans
        
        # Confidence interval in transformed space
        se_fit_trans = s_err_trans * np.sqrt(1.0/n + (x_grid_trans - x_trans_mean)**2 / ss_x_trans)
        ci_low_trans = y_grid_trans - t_crit * se_fit_trans
        ci_up_trans = y_grid_trans + t_crit * se_fit_trans
        
        # Prediction interval in transformed space
        se_pred_trans = s_err_trans * np.sqrt(1.0 + 1.0/n + (x_grid_trans - x_trans_mean)**2 / ss_x_trans)
        pi_low_trans = y_grid_trans - t_crit * se_pred_trans
        pi_up_trans = y_grid_trans + t_crit * se_pred_trans
        
        # Back-transform to original scale
        if model_type in [MODEL_LINEAR, MODEL_LOGARITHMIC]:
            y_fit = y_grid_trans
            ci_lower = ci_low_trans
            ci_upper = ci_up_trans
            pi_lower = pi_low_trans
            pi_upper = pi_up_trans
        elif model_type in [MODEL_EXPONENTIAL, MODEL_POWER]:
            y_fit = np.exp(y_grid_trans)
            ci_lower = np.exp(ci_low_trans)
            ci_upper = np.exp(ci_up_trans)
            pi_lower = np.exp(pi_low_trans)
            pi_upper = np.exp(pi_up_trans)
            
    else:
        # Quadratic curve: Y = aX^2 + bX + c
        a = fit_results['a']
        b = fit_results['b']
        c = fit_results['c']
        cov = fit_results['cov_matrix']
        
        y_fit = a * (x_grid ** 2) + b * x_grid + c
        
        # Calculate standard errors for fit: SE = sqrt(z^T * cov * z)
        # where z = [x0^2, x0, 1]^T
        se_fit = []
        for x0 in x_grid:
            z = np.array([x0**2, x0, 1.0])
            if cov is not None:
                var_y0 = z.dot(cov).dot(z)
                se_fit.append(np.sqrt(max(0, var_y0)))
            else:
                se_fit.append(0.0)
                
        se_fit = np.array(se_fit)
        
        ci_lower = y_fit - t_crit * se_fit
        ci_upper = y_fit + t_crit * se_fit
        
        # Prediction standard error: SE_pred = sqrt(s_err^2 + SE_fit^2)
        se_pred = np.sqrt(s_err**2 + se_fit**2)
        
        pi_lower = y_fit - t_crit * se_pred
        pi_upper = y_fit + t_crit * se_pred
        
    return y_fit, ci_lower, ci_upper, pi_lower, pi_upper

def predict_single_value(fit_results, x_val, confidence_level=0.95):
    """
    Predicts Y for a single X value, returning prediction, confidence & prediction intervals.
    """
    model_type = fit_results['model_type']
    
    if model_type == MODEL_SPLINE:
        cs = fit_results['cs']
        y_pred = float(cs(x_val))
        return {
            'prediction': y_pred,
            'se_fit': 0.0,
            'se_pred': 0.0,
            'ci': (y_pred, y_pred),
            'pi': (y_pred, y_pred)
        }
        
    n = fit_results['n']
    df_err = fit_results['df_err']
    s_err = fit_results['s_err']
    
    alpha = 1 - confidence_level
    t_crit = t.ppf(1 - alpha/2, df_err)
    
    if model_type != MODEL_QUADRATIC:
        # Validate domain for prediction
        if model_type in [MODEL_LOGARITHMIC, MODEL_POWER]:
            if x_val <= 0:
                raise ValueError("当前回归模型要求预测自变量输入值 X 必须大于 0。")
                
        # Transform x_val
        if model_type == MODEL_LINEAR:
            x_val_trans = x_val
        elif model_type == MODEL_LOGARITHMIC:
            x_val_trans = np.log(x_val)
        elif model_type == MODEL_EXPONENTIAL:
            x_val_trans = x_val
        elif model_type == MODEL_POWER:
            x_val_trans = np.log(x_val)
            
        slope_trans = fit_results['slope_trans']
        intercept_trans = fit_results['intercept_trans']
        x_trans_mean = fit_results['x_trans_mean']
        ss_x_trans = fit_results['ss_x_trans']
        s_err_trans = fit_results['s_err_trans']
        
        y_pred_trans = slope_trans * x_val_trans + intercept_trans
        
        # CI in transformed space
        se_fit_trans = s_err_trans * np.sqrt(1.0/n + (x_val_trans - x_trans_mean)**2 / ss_x_trans)
        ci_low_trans = y_pred_trans - t_crit * se_fit_trans
        ci_up_trans = y_pred_trans + t_crit * se_fit_trans
        
        # PI in transformed space
        se_pred_trans = s_err_trans * np.sqrt(1.0 + 1.0/n + (x_val_trans - x_trans_mean)**2 / ss_x_trans)
        pi_low_trans = y_pred_trans - t_crit * se_pred_trans
        pi_up_trans = y_pred_trans + t_crit * se_pred_trans
        
        # Back-transform to original scale
        if model_type in [MODEL_LINEAR, MODEL_LOGARITHMIC]:
            y_pred = y_pred_trans
            ci = (ci_low_trans, ci_up_trans)
            pi = (pi_low_trans, pi_up_trans)
            se_fit = se_fit_trans
            se_pred = se_pred_trans
        elif model_type in [MODEL_EXPONENTIAL, MODEL_POWER]:
            y_pred = np.exp(y_pred_trans)
            ci = (np.exp(ci_low_trans), np.exp(ci_up_trans))
            pi = (np.exp(pi_low_trans), np.exp(pi_up_trans))
            # Rough standard error approximation in original scale via delta method (optional, we focus on intervals)
            se_fit = se_fit_trans * y_pred
            se_pred = se_pred_trans * y_pred
            
    else:
        # Quadratic prediction: Y = aX^2 + bX + c
        a = fit_results['a']
        b = fit_results['b']
        c = fit_results['c']
        cov = fit_results['cov_matrix']
        
        y_pred = a * (x_val ** 2) + b * x_val + c
        
        z = np.array([x_val**2, x_val, 1.0])
        if cov is not None:
            var_y0 = z.dot(cov).dot(z)
            se_fit = np.sqrt(max(0, var_y0))
        else:
            se_fit = 0.0
            
        ci = (y_pred - t_crit * se_fit, y_pred + t_crit * se_fit)
        
        se_pred = np.sqrt(s_err**2 + se_fit**2)
        pi = (y_pred - t_crit * se_pred, y_pred + t_crit * se_pred)
        
    return {
        'prediction': y_pred,
        'se_fit': se_fit,
        'se_pred': se_pred,
        'ci': ci,
        'pi': pi
    }

def parse_image_to_tsv(image_path, engine_type='auto'):
    """
    Runs OCR on the image and attempts to reconstruct a tab-separated (TSV) table.
    engine_type can be 'auto', 'rapidocr', or 'easyocr'.
    """
    # Detect what is installed
    has_rapidocr = False
    try:
        from rapidocr_onnxruntime import RapidOCR
        has_rapidocr = True
    except ImportError:
        pass
        
    has_easyocr = False
    try:
        import easyocr
        has_easyocr = True
    except ImportError:
        pass
        
    results = []
    
    # Selection logic
    if engine_type == 'rapidocr' or (engine_type == 'auto' and has_rapidocr):
        if not has_rapidocr:
            raise ImportError("未在当前 Python 环境中检测到 rapidocr_onnxruntime 库。")
        from rapidocr_onnxruntime import RapidOCR
        engine = RapidOCR()
        ocr_res, elapse = engine(image_path)
        if ocr_res:
            results = ocr_res
    elif engine_type == 'easyocr' or (engine_type == 'auto' and has_easyocr):
        if not has_easyocr:
            raise ImportError("未在当前 Python 环境中检测到 easyocr 库。")
        import easyocr
        reader = easyocr.Reader(['ch_sim', 'en'])
        results = reader.readtext(image_path)
    else:
        raise ImportError("未检测到可用的本地 OCR 引擎。请先安装 rapidocr_onnxruntime 或 easyocr 库。")
        
    if not results:
        return ""
        
    items = []
    for bbox, text, conf in results:
        xs = [pt[0] for pt in bbox]
        ys = [pt[1] for pt in bbox]
        cx = sum(xs) / 4.0
        cy = sum(ys) / 4.0
        h = max(ys) - min(ys)
        items.append({
            'text': text.strip(),
            'cx': cx,
            'cy': cy,
            'h': h
        })
        
    # Sort items by cy (top to bottom)
    items.sort(key=lambda x: x['cy'])
    
    # Calculate average box height for row grouping threshold
    avg_h = sum(item['h'] for item in items) / len(items) if items else 10
    row_threshold = avg_h * 0.6
    
    rows = []
    current_row = []
    
    for item in items:
        if not current_row:
            current_row.append(item)
        else:
            # Compare cy of current item with the baseline cy of the current row
            if abs(item['cy'] - current_row[0]['cy']) < row_threshold:
                current_row.append(item)
            else:
                # Finish current row, sort it horizontally (left to right)
                current_row.sort(key=lambda x: x['cx'])
                rows.append(current_row)
                current_row = [item]
                
    if current_row:
        current_row.sort(key=lambda x: x['cx'])
        rows.append(current_row)
        
    # Reconstruct as TSV text
    lines = []
    for r in rows:
        row_str = "\t".join(item['text'] for item in r)
        lines.append(row_str)
        
    return "\n".join(lines)


