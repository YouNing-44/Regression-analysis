package com.example.linearregressionapp

import kotlin.math.*

enum class ModelType(val key: String, val label: String) {
    LINEAR("linear", "一元线性回归 (y = ax + b)"),
    LOGARITHMIC("logarithmic", "对数函数回归 (y = a ln(x) + b)"),
    EXPONENTIAL("exponential", "指数函数回归 (y = a e^(bx))"),
    POWER("power", "幂函数回归 (y = a x^b)"),
    QUADRATIC("quadratic", "二次多项式回归 (y = ax^2 + bx + c)"),
    SPLINE("spline", "三次样条插值 (Cubic Spline)")
}

data class RegressionResult(
    val modelType: ModelType,
    val n: Int,
    val dfErr: Int,
    val rValue: Double, // Pearson r
    val rSquared: Double,
    val adjRSquared: Double,
    val mse: Double,
    val rmse: Double,
    val mae: Double,
    val sErr: Double,
    val pValue: Double,
    val tCrit: Double,
    val xData: DoubleArray,
    val yData: DoubleArray,
    val yPred: DoubleArray,
    val residuals: DoubleArray,
    // Model coefficients (original scale)
    val a: Double,
    val b: Double,
    val c: Double = 0.0, // Used for quadratic
    // Confidence intervals (original scale)
    val aCi: Pair<Double, Double>,
    val bCi: Pair<Double, Double>,
    val cCi: Pair<Double, Double> = Pair(0.0, 0.0),
    // For calculation of confidence bands
    // Linear trans space parameters (not used directly in UI, but needed for prediction intervals)
    val xTransMean: Double = 0.0,
    val ssXTrans: Double = 0.0,
    val sErrTrans: Double = 0.0,
    val slopeTrans: Double = 0.0,
    val interceptTrans: Double = 0.0,
    // Quadratic matrix inverse elements (multiplied by sErr^2) for variance calculations
    val covMatrix: DoubleArray? = null, // 9 elements for 3x3 cov matrix
    val splineM: DoubleArray? = null // For cubic spline derivatives
)

data class PredictionResult(
    val prediction: Double,
    val seFit: Double,
    val sePred: Double,
    val ciLower: Double,
    val ciUpper: Double,
    val piLower: Double,
    val piUpper: Double
)

object RegressionSolver {

    // Lookup table for t critical value (alpha = 0.05, two-tailed, 95% confidence level)
    private val T_LIMITS_95 = doubleArrayOf(
        0.0,       // df = 0 (invalid)
        12.706,    // df = 1
        4.303,     // df = 2
        3.182,     // df = 3
        2.776,     // df = 4
        2.571,     // df = 5
        2.447,     // df = 6
        2.365,     // df = 7
        2.306,     // df = 8
        2.262,     // df = 9
        2.228,     // df = 10
        2.201,     // df = 11
        2.179,     // df = 12
        2.160,     // df = 13
        2.145,     // df = 14
        2.131,     // df = 15
        2.120,     // df = 16
        2.110,     // df = 17
        2.101,     // df = 18
        2.093,     // df = 19
        2.086,     // df = 20
        2.080,     // df = 21
        2.074,     // df = 22
        2.069,     // df = 23
        2.064,     // df = 24
        2.060,     // df = 25
        2.056,     // df = 26
        2.052,     // df = 27
        2.048,     // df = 28
        2.045,     // df = 29
        2.042      // df = 30
    )

    fun getTCriticalValue95(df: Int): Double {
        if (df <= 0) return 1.96
        if (df < T_LIMITS_95.size) {
            return T_LIMITS_95[df]
        }
        // Approximation for df > 30
        val dfD = df.toDouble()
        return 1.95996 + 2.37227 / dfD + 2.8225 / (dfD * dfD)
    }

    /**
     * Approximates Standard Normal Cumulative Distribution Function (CDF)
     */
    private fun normalCdf(z: Double): Double {
        if (z < 0.0) return 1.0 - normalCdf(-z)
        // Abramowitz & Stegun formula 26.2.17 (precision ~ 1.5e-7)
        val d1 = 0.0498673470
        val d2 = 0.0211410061
        val d3 = 0.0032776263
        val d4 = 0.0000380036
        val d5 = 0.0000488906
        val d6 = 0.0000053830
        val sum = 1.0 + d1 * z + d2 * z.pow(2) + d3 * z.pow(3) + d4 * z.pow(4) + d5 * z.pow(5) + d6 * z.pow(6)
        return 1.0 - 0.5 * sum.pow(-16)
    }

    /**
     * Approximates Student's t Cumulative Distribution Function (CDF) using Wallace's Z-score approximation
     */
    fun tCdf(t: Double, df: Int): Double {
        if (df <= 0) return normalCdf(t)
        val dfD = df.toDouble()
        val tSq = t * t
        val absT = abs(t)
        // Wallace Z approximation (1959)
        val inner = 1.0 + tSq / dfD
        if (inner <= 0.0) return if (t < 0.0) 0.0 else 1.0
        val z = sign(t) * sqrt(dfD * ln(inner) * (1.0 - 0.5 / dfD))
        return normalCdf(z)
    }

    fun tPValue(tStat: Double, df: Int): Double {
        val cdf = tCdf(tStat, df)
        val tail = if (cdf > 0.5) 1.0 - cdf else cdf
        return 2.0 * tail
    }

    fun fit(x: DoubleArray, y: DoubleArray, modelType: ModelType): RegressionResult {
        val n = x.size
        val minPoints = if (modelType == ModelType.QUADRATIC) 4 else 3
        if (n < minPoints) {
            throw IllegalArgumentException("有效数据点太少 (当前有 ${n} 个点)。${modelType.label}回归至少需要 ${minPoints} 个有效数据点。")
        }

        // Validate domain
        if (modelType == ModelType.LOGARITHMIC || modelType == ModelType.POWER) {
            val invalidCount = x.count { it <= 0.0 }
            if (invalidCount > 0) {
                throw IllegalArgumentException("【数学限制】对数和幂函数回归要求自变量的所有数值必须全部大于 0（当前有 ${invalidCount} 个非正数）。")
            }
        }
        if (modelType == ModelType.EXPONENTIAL || modelType == ModelType.POWER) {
            val invalidCount = y.count { it <= 0.0 }
            if (invalidCount > 0) {
                throw IllegalArgumentException("【数学限制】指数和幂函数回归要求因变量的所有数值必须全部大于 0（当前有 ${invalidCount} 个非正数）。")
            }
        }

        if (modelType == ModelType.SPLINE) {
            // Sort data by x
            val paired = x.indices.map { x[it] to y[it] }.sortedBy { it.first }
            val sortedX = paired.map { it.first }.toDoubleArray()
            val sortedY = paired.map { it.second }.toDoubleArray()
            
            // Check uniqueness of X
            for (i in 0 until n - 1) {
                if (abs(sortedX[i] - sortedX[i + 1]) < 1e-9) {
                    throw IllegalArgumentException("【数学限制】三次样条插值要求自变量 X 的数值必须全部唯一（不能含有重复的 X 值）。")
                }
            }
            
            // Compute h
            val h = DoubleArray(n - 1)
            for (i in 0 until n - 1) {
                h[i] = sortedX[i + 1] - sortedX[i]
            }
            
            // Set up tridiagonal system of size N = n - 2
            val N = n - 2
            val aThomas = DoubleArray(N)
            val bThomas = DoubleArray(N)
            val cThomas = DoubleArray(N)
            val dThomas = DoubleArray(N)
            
            for (k in 0 until N) {
                val i = k + 1 // index in nodes: 1 to n-2
                if (k > 0) {
                    aThomas[k] = h[i - 1]
                }
                bThomas[k] = 2.0 * (h[i - 1] + h[i])
                if (k < N - 1) {
                    cThomas[k] = h[i]
                }
                dThomas[k] = 6.0 * ((sortedY[i + 1] - sortedY[i]) / h[i] - (sortedY[i] - sortedY[i - 1]) / h[i - 1])
            }
            
            // Solve using Thomas Algorithm
            val cPrime = DoubleArray(N)
            val dPrime = DoubleArray(N)
            val u = DoubleArray(N)
            
            if (N > 0) {
                cPrime[0] = cThomas[0] / bThomas[0]
                dPrime[0] = dThomas[0] / bThomas[0]
                
                for (k in 1 until N) {
                    val denom = bThomas[k] - aThomas[k] * cPrime[k - 1]
                    cPrime[k] = cThomas[k] / denom
                    dPrime[k] = (dThomas[k] - aThomas[k] * dPrime[k - 1]) / denom
                }
                
                u[N - 1] = dPrime[N - 1]
                for (k in N - 2 downTo 0) {
                    u[k] = dPrime[k] - cPrime[k] * u[k + 1]
                }
            }
            
            // M derivatives: M[0] = 0, M[n-1] = 0, M[i] = u[i-1] for i in 1..n-2
            val M = DoubleArray(n)
            for (i in 1 until n - 1) {
                M[i] = u[i - 1]
            }
            
            // Prediction at training points is exactly y
            val yPred = sortedY.copyOf()
            val residuals = DoubleArray(n) { 0.0 }
            
            // Standard correlation metrics
            var sumXOrig = 0.0
            var sumYOrig = 0.0
            for (i in 0 until n) {
                sumXOrig += sortedX[i]
                sumYOrig += sortedY[i]
            }
            val meanXOrig = sumXOrig / n
            val meanYOrig = sumYOrig / n
            
            var numR = 0.0
            var denX = 0.0
            var denY = 0.0
            for (i in 0 until n) {
                val dx = sortedX[i] - meanXOrig
                val dy = sortedY[i] - meanYOrig
                numR += dx * dy
                denX += dx * dx
                denY += dy * dy
            }
            val rValue = if (denX > 0.0 && denY > 0.0) numR / sqrt(denX * denY) else 0.0
            
            return RegressionResult(
                modelType = ModelType.SPLINE,
                n = n,
                dfErr = n,
                rValue = rValue,
                rSquared = 1.0,
                adjRSquared = 1.0,
                mse = 0.0,
                rmse = 0.0,
                mae = 0.0,
                sErr = 0.0,
                pValue = 0.0,
                tCrit = 0.0,
                xData = sortedX,
                yData = sortedY,
                yPred = yPred,
                residuals = residuals,
                a = 0.0,
                b = 0.0,
                aCi = Pair(0.0, 0.0),
                bCi = Pair(0.0, 0.0),
                splineM = M
            )
        }

        if (modelType != ModelType.QUADRATIC) {
            val dfErr = n - 2
            val tCrit = getTCriticalValue95(dfErr)

            // Transformations
            val xTrans = DoubleArray(n)
            val yTrans = DoubleArray(n)
            for (i in 0 until n) {
                xTrans[i] = when (modelType) {
                    ModelType.LOGARITHMIC, ModelType.POWER -> ln(x[i])
                    else -> x[i]
                }
                yTrans[i] = when (modelType) {
                    ModelType.EXPONENTIAL, ModelType.POWER -> ln(y[i])
                    else -> y[i]
                }
            }

            // Simple Linear Regression on transformed variables
            var sumX = 0.0
            var sumY = 0.0
            var sumXX = 0.0
            var sumYY = 0.0
            var sumXY = 0.0
            for (i in 0 until n) {
                val xi = xTrans[i]
                val yi = yTrans[i]
                sumX += xi
                sumY += yi
                sumXX += xi * xi
                sumYY += yi * yi
                sumXY += xi * yi
            }

            val meanX = sumX / n
            val meanY = sumY / n

            val denom = n * sumXX - sumX * sumX
            if (abs(denom) < 1e-12) {
                throw IllegalArgumentException("自变量数据点重合或处于一条垂直线上，无法完成拟合。")
            }

            val slopeTrans = (n * sumXY - sumX * sumY) / denom
            val interceptTrans = meanY - slopeTrans * meanX

            // Transformed residuals & sErrTrans
            var ssResTrans = 0.0
            var ssXTrans = 0.0
            for (i in 0 until n) {
                val xi = xTrans[i]
                val yi = yTrans[i]
                val predTrans = slopeTrans * xi + interceptTrans
                val diffTrans = yi - predTrans
                ssResTrans += diffTrans * diffTrans
                ssXTrans += (xi - meanX) * (xi - meanX)
            }

            val sErrTrans = sqrt(ssResTrans / dfErr)
            val seSlopeTrans = if (ssXTrans > 0.0) sErrTrans / sqrt(ssXTrans) else 0.0
            val seInterceptTrans = if (ssXTrans > 0.0) sErrTrans * sqrt(1.0 / n + meanX * meanX / ssXTrans) else 0.0

            val tSlopeTrans = if (seSlopeTrans > 0.0) slopeTrans / seSlopeTrans else 0.0
            val pValue = tPValue(tSlopeTrans, dfErr)

            // Back-transform parameters to original scale
            val aOrig: Double
            val bOrig: Double
            val yPred = DoubleArray(n)
            val residuals = DoubleArray(n)

            when (modelType) {
                ModelType.LINEAR -> {
                    aOrig = slopeTrans
                    bOrig = interceptTrans
                    for (i in 0 until n) {
                        yPred[i] = aOrig * x[i] + bOrig
                        residuals[i] = y[i] - yPred[i]
                    }
                }
                ModelType.LOGARITHMIC -> {
                    aOrig = slopeTrans
                    bOrig = interceptTrans
                    for (i in 0 until n) {
                        yPred[i] = aOrig * ln(x[i]) + bOrig
                        residuals[i] = y[i] - yPred[i]
                    }
                }
                ModelType.EXPONENTIAL -> {
                    bOrig = slopeTrans
                    aOrig = exp(interceptTrans)
                    for (i in 0 until n) {
                        yPred[i] = aOrig * exp(bOrig * x[i])
                        residuals[i] = y[i] - yPred[i]
                    }
                }
                ModelType.POWER -> {
                    bOrig = slopeTrans
                    aOrig = exp(interceptTrans)
                    for (i in 0 until n) {
                        yPred[i] = aOrig * x[i].pow(bOrig)
                        residuals[i] = y[i] - yPred[i]
                    }
                }
                else -> throw IllegalStateException()
            }

            // Coefficient confidence intervals in transformed space, then back-transformed
            val slopeTransCi = Pair(slopeTrans - tCrit * seSlopeTrans, slopeTrans + tCrit * seSlopeTrans)
            val interceptTransCi = Pair(interceptTrans - tCrit * seInterceptTrans, interceptTrans + tCrit * seInterceptTrans)

            val aCi: Pair<Double, Double>
            val bCi: Pair<Double, Double>
            when (modelType) {
                ModelType.LINEAR, ModelType.LOGARITHMIC -> {
                    aCi = slopeTransCi
                    bCi = interceptTransCi
                }
                ModelType.EXPONENTIAL, ModelType.POWER -> {
                    aCi = Pair(exp(interceptTransCi.first), exp(interceptTransCi.second))
                    bCi = slopeTransCi
                }
                else -> throw IllegalStateException()
            }

            // Stats in original scale
            var ssRes = 0.0
            var ssTot = 0.0
            val meanYOrig = y.average()
            for (i in 0 until n) {
                val resVal = residuals[i]
                ssRes += resVal * resVal
                ssTot += (y[i] - meanYOrig) * (y[i] - meanYOrig)
            }

            val rSquared = if (ssTot > 0.0) 1.0 - (ssRes / ssTot) else 0.0
            val adjRSquared = if (ssTot > 0.0) 1.0 - (1.0 - rSquared) * (n - 1) / dfErr else rSquared
            val mse = ssRes / n
            val rmse = sqrt(mse)
            val mae = residuals.map { abs(it) }.average()
            val sErr = sqrt(ssRes / dfErr)

            // Pearson r
            val meanXOrig = x.average()
            var numR = 0.0
            var denX = 0.0
            var denY = 0.0
            for (i in 0 until n) {
                val dx = x[i] - meanXOrig
                val dy = y[i] - meanYOrig
                numR += dx * dy
                denX += dx * dx
                denY += dy * dy
            }
            val rValue = if (denX > 0.0 && denY > 0.0) numR / sqrt(denX * denY) else 0.0

            return RegressionResult(
                modelType = modelType,
                n = n,
                dfErr = dfErr,
                rValue = rValue,
                rSquared = rSquared,
                adjRSquared = adjRSquared,
                mse = mse,
                rmse = rmse,
                mae = mae,
                sErr = sErr,
                pValue = pValue,
                tCrit = tCrit,
                xData = x,
                yData = y,
                yPred = yPred,
                residuals = residuals,
                a = aOrig,
                b = bOrig,
                aCi = aCi,
                bCi = bCi,
                xTransMean = meanX,
                ssXTrans = ssXTrans,
                sErrTrans = sErrTrans,
                slopeTrans = slopeTrans,
                interceptTrans = interceptTrans
            )
        } else {
            // Solve Quadratic Model: Y = a X^2 + b X + c
            val dfErr = n - 3
            val tCrit = getTCriticalValue95(dfErr)

            // Compute powers and sums
            var sumX1 = 0.0
            var sumX2 = 0.0
            var sumX3 = 0.0
            var sumX4 = 0.0
            var sumY1 = 0.0
            var sumXY = 0.0
            var sumX2Y = 0.0

            for (i in 0 until n) {
                val xi = x[i]
                val yi = y[i]
                val xi2 = xi * xi
                sumX1 += xi
                sumX2 += xi2
                sumX3 += xi2 * xi
                sumX4 += xi2 * xi2
                sumY1 += yi
                sumXY += xi * yi
                sumX2Y += xi2 * yi
            }

            // Formulate matrix M and vector V
            // M = [ sumX4, sumX3, sumX2 ]
            //     [ sumX3, sumX2, sumX1 ]
            //     [ sumX2, sumX1, n     ]
            // V = [ sumX2Y, sumXY, sumY1 ]
            val m00 = sumX4; val m01 = sumX3; val m02 = sumX2
            val m10 = sumX3; val m11 = sumX2; val m12 = sumX1
            val m20 = sumX2; val m21 = sumX1; val m22 = n.toDouble()

            val v0 = sumX2Y
            val v1 = sumXY
            val v2 = sumY1

            // Determinant D
            val d = m00 * (m11 * m22 - m12 * m21) - m01 * (m10 * m22 - m12 * m20) + m02 * (m10 * m21 - m11 * m20)
            if (abs(d) < 1e-12) {
                throw IllegalArgumentException("计算矩阵行列式过近于 0，数据可能高度共线，拟合失败。")
            }

            // Cramer's rule determinants
            val da = v0 * (m11 * m22 - m12 * m21) - m01 * (v1 * m22 - m12 * v2) + m02 * (v1 * m21 - m11 * v2)
            val db = m00 * (v1 * m22 - m12 * v2) - v0 * (m10 * m22 - m12 * m20) + m02 * (m10 * v2 - v1 * m20)
            val dc = m00 * (m11 * v2 - v1 * m21) - m01 * (m10 * v2 - v1 * m20) + v0 * (m10 * m21 - m11 * m20)

            val aOrig = da / d
            val bOrig = db / d
            val cOrig = dc / d

            val yPred = DoubleArray(n)
            val residuals = DoubleArray(n)
            for (i in 0 until n) {
                val xi = x[i]
                yPred[i] = aOrig * xi * xi + bOrig * xi + cOrig
                residuals[i] = y[i] - yPred[i]
            }

            // Invert matrix M
            val c00 = m11 * m22 - m12 * m21
            val c01 = -(m10 * m22 - m12 * m20)
            val c02 = m10 * m21 - m11 * m20
            val c10 = -(m01 * m22 - m02 * m21)
            val c11 = m00 * m22 - m02 * m20
            val c12 = -(m00 * m21 - m01 * m20)
            val c20 = m01 * m12 - m02 * m11
            val c21 = -(m00 * m12 - m02 * m10)
            val c22 = m00 * m11 - m01 * m10

            val invM00 = c00 / d; val invM01 = c10 / d; val invM02 = c20 / d
            val invM10 = c01 / d; val invM11 = c11 / d; val invM12 = c21 / d
            val invM20 = c02 / d; val invM21 = c12 / d; val invM22 = c22 / d

            // Residual Variance in original scale
            var ssRes = 0.0
            var ssTot = 0.0
            val meanYOrig = y.average()
            for (i in 0 until n) {
                val resVal = residuals[i]
                ssRes += resVal * resVal
                ssTot += (y[i] - meanYOrig) * (y[i] - meanYOrig)
            }

            val sErr = sqrt(ssRes / dfErr)
            val sErrSq = sErr * sErr

            // Covariance matrix elements
            val cov00 = invM00 * sErrSq; val cov11 = invM11 * sErrSq; val cov22 = invM22 * sErrSq
            val cov = doubleArrayOf(
                invM00 * sErrSq, invM01 * sErrSq, invM02 * sErrSq,
                invM10 * sErrSq, invM11 * sErrSq, invM12 * sErrSq,
                invM20 * sErrSq, invM21 * sErrSq, invM22 * sErrSq
            )

            val seA = sqrt(max(0.0, cov00))
            val seB = sqrt(max(0.0, cov11))
            val seC = sqrt(max(0.0, cov22))

            val tStatA = if (seA > 0.0) aOrig / seA else 0.0
            val tStatB = if (seB > 0.0) bOrig / seB else 0.0
            val pValA = tPValue(tStatA, dfErr)
            val pValB = tPValue(tStatB, dfErr)
            val pValue = min(pValA, pValB) // lowest of a & b coefficients

            val aCi = Pair(aOrig - tCrit * seA, aOrig + tCrit * seA)
            val bCi = Pair(bOrig - tCrit * seB, bOrig + tCrit * seB)
            val cCi = Pair(cOrig - tCrit * seC, cOrig + tCrit * seC)

            val rSquared = if (ssTot > 0.0) 1.0 - (ssRes / ssTot) else 0.0
            val adjRSquared = if (ssTot > 0.0) 1.0 - (1.0 - rSquared) * (n - 1) / dfErr else rSquared
            val mse = ssRes / n
            val rmse = sqrt(mse)
            val mae = residuals.map { abs(it) }.average()

            // Pearson r (overall correlation between x and y)
            val meanXOrig = x.average()
            var numR = 0.0
            var denX = 0.0
            var denY = 0.0
            for (i in 0 until n) {
                val dx = x[i] - meanXOrig
                val dy = y[i] - meanYOrig
                numR += dx * dy
                denX += dx * dx
                denY += dy * dy
            }
            val rValue = if (denX > 0.0 && denY > 0.0) numR / sqrt(denX * denY) else 0.0

            return RegressionResult(
                modelType = ModelType.QUADRATIC,
                n = n,
                dfErr = dfErr,
                rValue = rValue,
                rSquared = rSquared,
                adjRSquared = adjRSquared,
                mse = mse,
                rmse = rmse,
                mae = mae,
                sErr = sErr,
                pValue = pValue,
                tCrit = tCrit,
                xData = x,
                yData = y,
                yPred = yPred,
                residuals = residuals,
                a = aOrig,
                b = bOrig,
                c = cOrig,
                aCi = aCi,
                bCi = bCi,
                cCi = cCi,
                covMatrix = cov
            )
        }
    }

    fun predictSingle(fitRes: RegressionResult, xVal: Double): PredictionResult {
        val modelType = fitRes.modelType
        val n = fitRes.n
        val dfErr = fitRes.dfErr
        val sErr = fitRes.sErr
        val tCrit = fitRes.tCrit

        if (modelType == ModelType.SPLINE) {
            val prediction = evaluateSpline(
                fitRes.xData,
                fitRes.yData,
                fitRes.splineM ?: DoubleArray(n),
                xVal
            )
            return PredictionResult(
                prediction = prediction,
                seFit = 0.0,
                sePred = 0.0,
                ciLower = prediction,
                ciUpper = prediction,
                piLower = prediction,
                piUpper = prediction
            )
        }

        if (modelType != ModelType.QUADRATIC) {
            if (modelType == ModelType.LOGARITHMIC || modelType == ModelType.POWER) {
                if (xVal <= 0.0) {
                    throw IllegalArgumentException("【数学限制】当前拟合模型要求预测输入值 X 必须大于 0。")
                }
            }

            // Transform xVal
            val xValTrans = when (modelType) {
                ModelType.LOGARITHMIC, ModelType.POWER -> ln(xVal)
                else -> xVal
            }

            val yPredTrans = fitRes.slopeTrans * xValTrans + fitRes.interceptTrans

            // Confidence interval for fit in transformed space:
            // seFitTrans = sErrTrans * sqrt(1/n + (xTrans - meanXTrans)^2 / ssXTrans)
            val diffXTrans = xValTrans - fitRes.xTransMean
            val term = if (fitRes.ssXTrans > 0.0) (diffXTrans * diffXTrans) / fitRes.ssXTrans else 0.0
            val seFitTrans = fitRes.sErrTrans * sqrt(1.0 / n + term)
            val ciLowTrans = yPredTrans - tCrit * seFitTrans
            val ciUpTrans = yPredTrans + tCrit * seFitTrans

            // Prediction interval for single point:
            val sePredTrans = fitRes.sErrTrans * sqrt(1.0 + 1.0 / n + term)
            val piLowTrans = yPredTrans - tCrit * sePredTrans
            val piUpTrans = yPredTrans + tCrit * sePredTrans

            // Back-transform to original scale
            val prediction: Double
            val ciLower: Double
            val ciUpper: Double
            val piLower: Double
            val piUpper: Double
            val seFit: Double
            val sePred: Double

            when (modelType) {
                ModelType.LINEAR, ModelType.LOGARITHMIC -> {
                    prediction = yPredTrans
                    ciLower = ciLowTrans
                    ciUpper = ciUpTrans
                    piLower = piLowTrans
                    piUpper = piUpTrans
                    seFit = seFitTrans
                    sePred = sePredTrans
                }
                ModelType.EXPONENTIAL, ModelType.POWER -> {
                    prediction = exp(yPredTrans)
                    ciLower = exp(ciLowTrans)
                    ciUpper = exp(ciUpTrans)
                    piLower = exp(piLowTrans)
                    piUpper = exp(piUpTrans)
                    // Approximation in original scale via Delta method
                    seFit = seFitTrans * prediction
                    sePred = sePredTrans * prediction
                }
                else -> throw IllegalStateException()
            }

            return PredictionResult(
                prediction = prediction,
                seFit = seFit,
                sePred = sePred,
                ciLower = ciLower,
                ciUpper = ciUpper,
                piLower = piLower,
                piUpper = piUpper
            )

        } else {
            // Quadratic
            val a = fitRes.a
            val b = fitRes.b
            val c = fitRes.c
            val cov = fitRes.covMatrix

            val prediction = a * xVal * xVal + b * xVal + c

            // seFit = sqrt(z^T * Cov * z) where z = [xVal^2, xVal, 1]^T
            val z0 = xVal * xVal
            val z1 = xVal
            val z2 = 1.0

            val seFit: Double
            if (cov != null && cov.size == 9) {
                // Cov product z^T * cov * z
                val k00 = cov[0]; val k01 = cov[1]; val k02 = cov[2]
                val k10 = cov[3]; val k11 = cov[4]; val k12 = cov[5]
                val k20 = cov[6]; val k21 = cov[7]; val k22 = cov[8]

                val p0 = k00 * z0 + k01 * z1 + k02 * z2
                val p1 = k10 * z0 + k11 * z1 + k12 * z2
                val p2 = k20 * z0 + k21 * z1 + k22 * z2

                val varY0 = z0 * p0 + z1 * p1 + z2 * p2
                seFit = sqrt(max(0.0, varY0))
            } else {
                seFit = 0.0
            }

            val ciLower = prediction - tCrit * seFit
            val ciUpper = prediction + tCrit * seFit

            val sePred = sqrt(sErr * sErr + seFit * seFit)
            val piLower = prediction - tCrit * sePred
            val piUpper = prediction + tCrit * sePred

            return PredictionResult(
                prediction = prediction,
                seFit = seFit,
                sePred = sePred,
                ciLower = ciLower,
                ciUpper = ciUpper,
                piLower = piLower,
                piUpper = piUpper
            )
        }
    }

    private fun evaluateSpline(sortedX: DoubleArray, sortedY: DoubleArray, M: DoubleArray, xVal: Double): Double {
        val n = sortedX.size
        if (n == 0) return 0.0
        if (n == 1) return sortedY[0]
        
        var i = 0
        if (xVal <= sortedX[0]) {
            i = 0
        } else if (xVal >= sortedX[n - 1]) {
            i = n - 2
        } else {
            var low = 0
            var high = n - 2
            while (low <= high) {
                val mid = (low + high) / 2
                if (xVal >= sortedX[mid] && xVal <= sortedX[mid + 1]) {
                    i = mid
                    break
                } else if (xVal < sortedX[mid]) {
                    high = mid - 1
                } else {
                    low = mid + 1
                }
            }
        }
        
        val h = sortedX[i + 1] - sortedX[i]
        if (h <= 0.0) return sortedY[i]
        
        val mThis = M[i]
        val mNext = M[i + 1]
        
        val term1 = mNext / (6.0 * h) * (xVal - sortedX[i]).pow(3)
        val term2 = mThis / (6.0 * h) * (sortedX[i + 1] - xVal).pow(3)
        val term3 = (sortedY[i + 1] / h - h * mNext / 6.0) * (xVal - sortedX[i])
        val term4 = (sortedY[i] / h - h * mThis / 6.0) * (sortedX[i + 1] - xVal)
        
        return term1 + term2 + term3 + term4
    }
}
