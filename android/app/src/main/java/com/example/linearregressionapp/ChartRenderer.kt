package com.example.linearregressionapp

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import kotlin.math.*

object ChartRenderer {

    fun drawChart(
        canvas: Canvas,
        width: Int,
        height: Int,
        res: RegressionResult,
        isDarkTheme: Boolean,
        showEquation: Boolean,
        showRSquared: Boolean,
        showPoints: Boolean = true,
        showLine: Boolean = true,
        pointColorHex: String = "",
        lineColorHex: String = "",
        results: Map<String, RegressionResult> = emptyMap(),
        xColName: String = "X",
        yColName: String = "Y",
        lineStyle: String = "solid"
    ) {
        val baseSize = minOf(width, height).toFloat()
        val marginLeft = baseSize * 0.14f
        val marginRight = baseSize * 0.06f
        val marginTop = baseSize * 0.08f
        val marginBottom = baseSize * 0.12f
        val textSize = baseSize * 0.026f
        val titleTextSize = baseSize * 0.035f
        val pointRadius = baseSize * 0.009f

        // Theme colors
        val bgColor = if (isDarkTheme) 0xFF121212.toInt() else 0xFFFFFFFF.toInt()
        val gridColor = if (isDarkTheme) 0xFF2C2C2C.toInt() else 0xFFE0E0E0.toInt()
        val axisColor = if (isDarkTheme) 0xFF555555.toInt() else 0xFF9E9E9E.toInt()
        val textColor = if (isDarkTheme) 0xFFDDDDDD.toInt() else 0xFF212121.toInt()

        // Premium multi-series color palettes
        val seriesColorsLight = listOf(
            0xFF00796B.toInt(), // Teal
            0xFF6200EE.toInt(), // Purple
            0xFFD81B60.toInt(), // Pink
            0xFF1E88E5.toInt(), // Blue
            0xFFF4511E.toInt(), // Orange
            0xFF43A047.toInt(), // Green
            0xFFE53935.toInt()  // Red
        )
        val seriesColorsDark = listOf(
            0xFF4DB6AC.toInt(), // Light Teal
            0xFFBB86FC.toInt(), // Light Purple
            0xFFF48FB1.toInt(), // Light Pink
            0xFF90CAF9.toInt(), // Light Blue
            0xFFFFAB91.toInt(), // Light Orange
            0xFFA5D6A7.toInt(), // Light Green
            0xFFEF9A9A.toInt()  // Light Red
        )

        // Paints
        val bgPaint = Paint().apply {
            color = bgColor
            style = Paint.Style.FILL
        }
        val gridPaint = Paint().apply {
            color = gridColor
            style = Paint.Style.STROKE
            strokeWidth = baseSize * 0.002f
        }
        val axisPaint = Paint().apply {
            color = axisColor
            style = Paint.Style.STROKE
            strokeWidth = baseSize * 0.004f
        }
        val textPaint = Paint().apply {
            color = textColor
            isAntiAlias = true
            this.textSize = textSize
        }
        val dataPointStrokePaint = Paint().apply {
            color = if (isDarkTheme) 0xFF121212.toInt() else 0xFFFFFFFF.toInt()
            isAntiAlias = true
            style = Paint.Style.STROKE
            strokeWidth = baseSize * 0.002f
        }

        // 1. Draw Background
        canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), bgPaint)

        // Determine active results map
        val activeResults = if (results.isNotEmpty()) results else mapOf(yColName to res)
        
        // Find global scale limits
        var xMin = Double.MAX_VALUE
        var xMax = -Double.MAX_VALUE
        var yMinData = Double.MAX_VALUE
        var yMaxData = -Double.MAX_VALUE

        for (r in activeResults.values) {
            xMin = minOf(xMin, r.xData.minOrNull() ?: 0.0)
            xMax = maxOf(xMax, r.xData.maxOrNull() ?: 1.0)
            yMinData = minOf(yMinData, r.yData.minOrNull() ?: 0.0)
            yMaxData = maxOf(yMaxData, r.yData.maxOrNull() ?: 1.0)
        }
        
        if (xMin == Double.MAX_VALUE) xMin = 0.0
        if (xMax == -Double.MAX_VALUE) xMax = 1.0
        if (yMinData == Double.MAX_VALUE) yMinData = 0.0
        if (yMaxData == -Double.MAX_VALUE) yMaxData = 1.0

        // Calculate curves for each series
        val curvePointsList = mutableListOf<Triple<DoubleArray, DoubleArray, DoubleArray>>()
        var rawMinY = yMinData
        var rawMaxY = yMaxData

        val curveX = DoubleArray(50) { idx ->
            xMin + idx * (xMax - xMin) / 49.0
        }

        for (r in activeResults.values) {
            val cY = DoubleArray(50)
            val cCiLow = DoubleArray(50)
            val cCiUp = DoubleArray(50)
            for (i in curveX.indices) {
                val xVal = curveX[i]
                val pred = RegressionSolver.predictSingle(r, xVal)
                cY[i] = pred.prediction
                cCiLow[i] = pred.ciLower
                cCiUp[i] = pred.ciUpper
            }
            curvePointsList.add(Triple(cY, cCiLow, cCiUp))
            rawMinY = minOf(rawMinY, cY.minOrNull() ?: rawMinY, cCiLow.minOrNull() ?: rawMinY)
            rawMaxY = maxOf(rawMaxY, cY.maxOrNull() ?: rawMaxY, cCiUp.maxOrNull() ?: rawMaxY)
        }

        // Margined limits
        val rangeXData = xMax - xMin
        val plotMinX = xMin - rangeXData * 0.05
        val plotMaxX = xMax + rangeXData * 0.05

        val rangeYData = rawMaxY - rawMinY
        val plotMinY = rawMinY - rangeYData * 0.05
        val plotMaxY = rawMaxY + rangeYData * 0.05

        val finalMinX = plotMinX
        val finalMaxX = plotMaxX
        val finalMinY = plotMinY
        val finalMaxY = plotMaxY

        val rangeX = if (abs(finalMaxX - finalMinX) < 1e-9) 1.0 else finalMaxX - finalMinX
        val rangeY = if (abs(finalMaxY - finalMinY) < 1e-9) 1.0 else finalMaxY - finalMinY

        val plotWidth = width - marginLeft - marginRight
        val plotHeight = height - marginTop - marginBottom

        fun toScreenX(xVal: Double): Float {
            return marginLeft + ((xVal - finalMinX) / rangeX * plotWidth).toFloat()
        }

        fun toScreenY(yVal: Double): Float {
            return marginTop + ((1.0 - (yVal - finalMinY) / rangeY) * plotHeight).toFloat()
        }

        // 2. Draw Grid & Ticks (5 intervals)
        val steps = 5
        for (i in 0..steps) {
            val pct = i.toDouble() / steps
            val gx = finalMinX + pct * rangeX
            val gy = finalMinY + pct * rangeY

            val px = toScreenX(gx)
            val py = toScreenY(gy)

            // Vertical grid line
            canvas.drawLine(px, marginTop, px, height - marginBottom, gridPaint)
            // Horizontal grid line
            canvas.drawLine(marginLeft, py, width - marginRight, py, gridPaint)

            // Tick labels formatting
            val xLabel = String.format(java.util.Locale.US, "%.2f", gx)
            val yLabel = String.format(java.util.Locale.US, "%.2f", gy)

            // Draw X label
            textPaint.textAlign = Paint.Align.CENTER
            canvas.drawText(xLabel, px, height - marginBottom + textSize * 1.1f, textPaint)

            // Draw Y label
            textPaint.textAlign = Paint.Align.RIGHT
            canvas.drawText(yLabel, marginLeft - textSize * 0.4f, py + textSize * 0.35f, textPaint)
        }
                        
        // 3. Draw Axis Lines
        canvas.drawRect(marginLeft, marginTop, width - marginRight, height - marginBottom, axisPaint)

        // Draw multiple Y series (Confidence Bands, Lines, Points)
        activeResults.values.forEachIndexed { idx, r ->
            val sColor = if (isDarkTheme) {
                if (activeResults.size == 1 && lineColorHex.isNotEmpty()) {
                    try { android.graphics.Color.parseColor(lineColorHex) } catch(e: Exception) { seriesColorsDark[0] }
                } else {
                    seriesColorsDark[idx % seriesColorsDark.size]
                }
            } else {
                if (activeResults.size == 1 && lineColorHex.isNotEmpty()) {
                    try { android.graphics.Color.parseColor(lineColorHex) } catch(e: Exception) { seriesColorsLight[0] }
                } else {
                    seriesColorsLight[idx % seriesColorsLight.size]
                }
            }
            
            val pColor = if (isDarkTheme) {
                if (activeResults.size == 1 && pointColorHex.isNotEmpty()) {
                    try { android.graphics.Color.parseColor(pointColorHex) } catch(e: Exception) { seriesColorsDark[0] }
                } else {
                    seriesColorsDark[idx % seriesColorsDark.size]
                }
            } else {
                if (activeResults.size == 1 && pointColorHex.isNotEmpty()) {
                    try { android.graphics.Color.parseColor(pointColorHex) } catch(e: Exception) { seriesColorsLight[0] }
                } else {
                    seriesColorsLight[idx % seriesColorsLight.size]
                }
            }

            val bandColor = (sColor and 0x00FFFFFF) or 0x15000000 // 8% opacity

            val (cY, cCiLow, cCiUp) = curvePointsList[idx]

            // 4. Draw Confidence Bands
            val bandPaint = Paint().apply {
                color = bandColor
                isAntiAlias = true
                style = Paint.Style.FILL
            }
            val bandPath = Path()
            for (j in curveX.indices) {
                val px = toScreenX(curveX[j])
                val py = toScreenY(cCiLow[j])
                if (j == 0) {
                    bandPath.moveTo(px, py)
                } else {
                    bandPath.lineTo(px, py)
                }
            }
            for (j in curveX.indices.reversed()) {
                val px = toScreenX(curveX[j])
                val py = toScreenY(cCiUp[j])
                bandPath.lineTo(px, py)
            }
            bandPath.close()
            canvas.drawPath(bandPath, bandPaint)

            // 5. Draw Fitted Regression Line
            if (showLine) {
                val linePaint = Paint().apply {
                    color = sColor
                    isAntiAlias = true
                    style = Paint.Style.STROKE
                    strokeWidth = baseSize * 0.005f
                    when (lineStyle) {
                        "dashed" -> pathEffect = android.graphics.DashPathEffect(floatArrayOf(baseSize * 0.02f, baseSize * 0.01f), 0f)
                        "dashdot" -> pathEffect = android.graphics.DashPathEffect(floatArrayOf(baseSize * 0.02f, baseSize * 0.01f, baseSize * 0.005f, baseSize * 0.01f), 0f)
                        "dotted" -> pathEffect = android.graphics.DashPathEffect(floatArrayOf(baseSize * 0.005f, baseSize * 0.01f), 0f)
                        else -> { /* solid */ }
                    }
                }
                val linePath = Path()
                for (j in curveX.indices) {
                    val px = toScreenX(curveX[j])
                    val py = toScreenY(cY[j])
                    if (j == 0) {
                        linePath.moveTo(px, py)
                    } else {
                        linePath.lineTo(px, py)
                    }
                }
                canvas.drawPath(linePath, linePaint)
            }

            // 6. Draw Original Data Points
            if (showPoints) {
                val dataPointPaint = Paint().apply {
                    color = pColor
                    isAntiAlias = true
                    style = Paint.Style.FILL
                }
                for (j in r.xData.indices) {
                    val px = toScreenX(r.xData[j])
                    val py = toScreenY(r.yData[j])
                    canvas.drawCircle(px, py, pointRadius, dataPointPaint)
                    canvas.drawCircle(px, py, pointRadius, dataPointStrokePaint)
                }
            }
        }

        // 7. Draw Labels
        textPaint.textSize = titleTextSize
        textPaint.textAlign = Paint.Align.CENTER
        textPaint.isFakeBoldText = true
        val chartTitle = if (activeResults.size == 1) "回归分析拟合曲线图 (${yColName})" else "多系列回归分析拟合图"
        canvas.drawText(chartTitle, width / 2f, marginTop * 0.65f, textPaint)

        textPaint.textSize = textSize
        textPaint.isFakeBoldText = false
        canvas.drawText(xColName, width / 2f, height - marginBottom + textSize * 2.3f, textPaint)

        canvas.save()
        canvas.rotate(-90f, marginLeft * 0.3f, height / 2f)
        val yLabel = if (activeResults.size == 1) yColName else "因变量 (Y 系列)"
        canvas.drawText(yLabel, marginLeft * 0.3f, height / 2f, textPaint)
        canvas.restore()

        // 8. Draw Equation Card Overlay (only for single series to prevent overlaps)
        if (activeResults.size == 1 && (showEquation || showRSquared)) {
            val primaryRes = activeResults.values.first()
            val linesList = mutableListOf<String>()
            if (showEquation) {
                val eqText = when (primaryRes.modelType) {
                    ModelType.LINEAR -> String.format(java.util.Locale.US, "y = %.4f * x + %.4f", primaryRes.a, primaryRes.b)
                    ModelType.LOGARITHMIC -> String.format(java.util.Locale.US, "y = %.4f * ln(x) + %.4f", primaryRes.a, primaryRes.b)
                    ModelType.EXPONENTIAL -> String.format(java.util.Locale.US, "y = %.4f * e^(%.4f * x)", primaryRes.a, primaryRes.b)
                    ModelType.POWER -> String.format(java.util.Locale.US, "y = %.4f * x^(%.4f)", primaryRes.a, primaryRes.b)
                    ModelType.QUADRATIC -> String.format(java.util.Locale.US, "y = %.4f * x² + %.4f * x + %.4f", primaryRes.a, primaryRes.b, primaryRes.c)
                    ModelType.SPLINE -> "三次样条插值 (分段曲线)"
                }
                linesList.add(eqText)
            }
            if (showRSquared) {
                val r2Text = String.format(java.util.Locale.US, "R² = %.4f", primaryRes.rSquared)
                val rText = String.format(java.util.Locale.US, "r = %.4f", primaryRes.rValue)
                linesList.add(r2Text)
                linesList.add(rText)
            }

            val cardLeft = marginLeft + baseSize * 0.03f
            val cardTop = marginTop + baseSize * 0.03f
            val cardWidth = baseSize * 0.44f
            val cardHeight = baseSize * (0.025f + linesList.size * 0.04f)

            val cardPaint = Paint().apply {
                color = if (isDarkTheme) 0xDD2C2C2C.toInt() else 0xDDF5F5F5.toInt()
                style = Paint.Style.FILL
            }
            val cardBorderPaint = Paint().apply {
                color = if (isDarkTheme) 0xFF555555.toInt() else 0xFFCCCCCC.toInt()
                style = Paint.Style.STROKE
                strokeWidth = baseSize * 0.003f
            }

            canvas.drawRoundRect(cardLeft, cardTop, cardLeft + cardWidth, cardTop + cardHeight, baseSize * 0.015f, baseSize * 0.015f, cardPaint)
            canvas.drawRoundRect(cardLeft, cardTop, cardLeft + cardWidth, cardTop + cardHeight, baseSize * 0.015f, baseSize * 0.015f, cardBorderPaint)

            val cardTextPaint = Paint(textPaint).apply {
                this.textSize = baseSize * 0.022f
                textAlign = Paint.Align.LEFT
                isFakeBoldText = false
            }

            for (idx in linesList.indices) {
                val lineY = cardTop + baseSize * (0.04f + idx * 0.04f)
                canvas.drawText(linesList[idx], cardLeft + baseSize * 0.02f, lineY, cardTextPaint)
            }
        }

        // 9. Draw Legend (when multiple series are rendered)
        if (activeResults.size > 1) {
            val legendNames = activeResults.keys.toList()
            val itemHeight = baseSize * 0.035f
            val legendX = width - marginRight - baseSize * 0.02f
            var legendY = marginTop + baseSize * 0.02f
            
            textPaint.textSize = baseSize * 0.020f
            textPaint.textAlign = Paint.Align.RIGHT

            for (idx in legendNames.indices) {
                val name = legendNames[idx]
                val sColor = if (isDarkTheme) {
                    seriesColorsDark[idx % seriesColorsDark.size]
                } else {
                    seriesColorsLight[idx % seriesColorsLight.size]
                }
                
                val dotPaint = Paint().apply {
                    color = sColor
                    style = Paint.Style.FILL
                    isAntiAlias = true
                }
                
                // Draw color dot
                val dotX = legendX - textPaint.measureText(name) - baseSize * 0.018f
                canvas.drawCircle(dotX, legendY - baseSize * 0.007f, baseSize * 0.008f, dotPaint)
                
                // Draw name
                textPaint.color = textColor
                canvas.drawText(name, legendX, legendY, textPaint)
                
                legendY += itemHeight
            }
        }
    }
}
