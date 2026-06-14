package com.example.linearregressionapp

import kotlin.math.abs

data class OcrItem(
    val text: String,
    val cx: Float,
    val cy: Float,
    val h: Float
)

object TableReconstructor {

    fun reconstruct(items: List<OcrItem>): String {
        if (items.isEmpty()) return ""

        // Filter out empty items
        val cleanItems = items.map { it.copy(text = it.text.trim()) }.filter { it.text.isNotEmpty() }
        if (cleanItems.isEmpty()) return ""

        // Sort items by vertical center coordinate (top to bottom)
        val sortedItems = cleanItems.sortedBy { it.cy }

        // Compute average height of the text blocks to use as a dynamic threshold
        val avgH = sortedItems.map { it.h }.average().toFloat()
        val rowThreshold = avgH * 0.6f

        val rows = mutableListOf<MutableList<OcrItem>>()
        var currentRow = mutableListOf<OcrItem>()

        for (item in sortedItems) {
            if (currentRow.isEmpty()) {
                currentRow.add(item)
            } else {
                // If the vertical difference between current item and first item of the current row is small,
                // group it into the same row.
                val firstInRow = currentRow[0]
                if (abs(item.cy - firstInRow.cy) < rowThreshold) {
                    currentRow.add(item)
                } else {
                    // Close the current row, sort it horizontally (left to right), and start a new row.
                    currentRow.sortBy { it.cx }
                    rows.add(currentRow)
                    currentRow = mutableListOf(item)
                }
            }
        }
        if (currentRow.isNotEmpty()) {
            currentRow.sortBy { it.cx }
            rows.add(currentRow)
        }

        // Build the TSV table
        val builder = java.lang.StringBuilder()
        for (r in rows) {
            val rowStr = r.joinToString("\t") { it.text }
            builder.append(rowStr).append("\n")
        }

        return builder.toString().trim()
    }
}
