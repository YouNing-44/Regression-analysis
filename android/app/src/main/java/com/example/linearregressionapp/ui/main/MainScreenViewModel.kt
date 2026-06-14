package com.example.linearregressionapp.ui.main

import android.content.Context
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.linearregressionapp.*
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ParsedData(
    val headers: List<String>,
    val columns: Map<String, List<Double?>>
)

data class MainScreenUiState(
    val tableData: List<List<String>> = listOf(
        listOf("X", "Y"),
        listOf("1.0", "2.1"),
        listOf("2.0", "3.9"),
        listOf("3.0", "6.1"),
        listOf("4.0", "8.3"),
        listOf("5.0", "9.9")
    ),
    val isOcrRunning: Boolean = false,
    val ocrError: String? = null,
    val parsedData: ParsedData? = null,
    val parseError: String? = null,
    val headers: List<String> = emptyList(),
    val selectedXCol: String = "",
    val selectedYCol: String = "",
    val selectedYCols: List<String> = emptyList(),
    val selectedModel: ModelType = ModelType.LINEAR,
    val regressionResult: RegressionResult? = null,
    val regressionResults: Map<String, RegressionResult> = emptyMap(),
    val predictionXInput: String = "",
    val predictionResult: PredictionResult? = null,
    val predictionError: String? = null,
    val activeTab: Int = 0,
    val showEquationOnExport: Boolean = true,
    val showRSquaredOnExport: Boolean = true,
    val showPointsOnPlot: Boolean = true,
    val showLineOnPlot: Boolean = true,
    val pointColorHex: String = "#00796B",
    val lineColorHex: String = "#6200EE",
    val lineStyle: String = "solid"
)

class MainScreenViewModel : ViewModel() {

    private val _uiState = MutableStateFlow(MainScreenUiState())
    val uiState: StateFlow<MainScreenUiState> = _uiState.asStateFlow()

    init {
        // Parse the default dataset on launch
        parseData()
    }

    fun updateTableCell(row: Int, col: Int, value: String) {
        val currentTable = _uiState.value.tableData.map { it.toMutableList() }.toMutableList()
        if (row < currentTable.size && col < currentTable[row].size) {
            currentTable[row][col] = value
            _uiState.update { it.copy(tableData = currentTable, parseError = null, regressionResult = null) }
        }
    }
    
    fun addTableRow() {
        val currentTable = _uiState.value.tableData.toMutableList()
        val cols = if (currentTable.isNotEmpty()) currentTable[0].size else 2
        currentTable.add(List(cols) { "" })
        _uiState.update { it.copy(tableData = currentTable) }
    }
    
    fun removeTableRow() {
        val currentTable = _uiState.value.tableData.toMutableList()
        if (currentTable.size > 1) { // Keep headers at least
            currentTable.removeLast()
            _uiState.update { it.copy(tableData = currentTable) }
        }
    }
    
    fun addTableCol() {
        val currentTable = _uiState.value.tableData.map { it.toMutableList() }.toMutableList()
        if (currentTable.isNotEmpty()) {
            val nextColIdx = currentTable[0].size + 1
            currentTable[0].add("Col_$nextColIdx")
            for (i in 1 until currentTable.size) {
                currentTable[i].add("")
            }
            _uiState.update { it.copy(tableData = currentTable) }
            parseData()
        }
    }

    fun removeTableCol() {
        val currentTable = _uiState.value.tableData.map { it.toMutableList() }.toMutableList()
        if (currentTable.isNotEmpty() && currentTable[0].size > 2) {
            for (i in 0 until currentTable.size) {
                currentTable[i].removeLast()
            }
            _uiState.update { it.copy(tableData = currentTable, regressionResult = null, regressionResults = emptyMap()) }
            parseData()
        }
    }

    fun setActiveTab(tab: Int) {
        _uiState.update { it.copy(activeTab = tab) }
    }

    fun updateShowEquationOnExport(show: Boolean) {
        _uiState.update { it.copy(showEquationOnExport = show) }
    }

    fun updateShowRSquaredOnExport(show: Boolean) {
        _uiState.update { it.copy(showRSquaredOnExport = show) }
    }
    
    fun updateShowPointsOnPlot(show: Boolean) {
        _uiState.update { it.copy(showPointsOnPlot = show) }
    }
    
    fun updateShowLineOnPlot(show: Boolean) {
        _uiState.update { it.copy(showLineOnPlot = show) }
    }
    
    fun updatePointColorHex(hex: String) {
        _uiState.update { it.copy(pointColorHex = hex) }
    }
    
    fun updateLineColorHex(hex: String) {
        _uiState.update { it.copy(lineColorHex = hex) }
    }

    fun updateLineStyle(style: String) {
        _uiState.update { it.copy(lineStyle = style) }
    }

    fun onXColSelected(col: String) {
        _uiState.update {
            val updatedYCols = it.selectedYCols.filter { yCol -> yCol != col }
            it.copy(
                selectedXCol = col,
                selectedYCols = updatedYCols,
                regressionResult = null,
                regressionResults = emptyMap()
            )
        }
    }

    fun onYColSelected(col: String) {
        _uiState.update { it.copy(selectedYCol = col, regressionResult = null) }
    }

    fun toggleYColSelected(col: String) {
        _uiState.update {
            val current = it.selectedYCols.toMutableList()
            if (current.contains(col)) {
                current.remove(col)
            } else {
                current.add(col)
            }
            it.copy(
                selectedYCols = current,
                regressionResult = null,
                regressionResults = emptyMap()
            )
        }
    }

    fun onModelSelected(model: ModelType) {
        _uiState.update { it.copy(selectedModel = model, regressionResult = null) }
    }

    fun updatePredictionX(xStr: String) {
        _uiState.update { it.copy(predictionXInput = xStr, predictionResult = null, predictionError = null) }
    }

    fun loadDemoData() {
        val demoTable = listOf(
            listOf("学习时长", "期末成绩"),
            listOf("2.5", "53"), listOf("3.0", "56"), listOf("4.0", "64"),
            listOf("4.5", "68"), listOf("5.0", "70"), listOf("5.5", "75"),
            listOf("6.0", "78"), listOf("7.0", "82"), listOf("7.5", "86"),
            listOf("8.0", "88"), listOf("9.0", "92"), listOf("9.5", "94"),
            listOf("10.0", "97"), listOf("11.0", "99"), listOf("12.0", "100")
        )
        _uiState.update { it.copy(tableData = demoTable, parseError = null, regressionResult = null) }
        parseData()
    }

    fun parseData() {
        val table = _uiState.value.tableData
        if (table.isEmpty()) {
            _uiState.update { it.copy(parseError = "表格数据为空。") }
            return
        }

        try {
            val headers = table[0].mapIndexed { idx, name -> name.trim().ifEmpty { "列${idx + 1}" } }
            val dataRows = table.subList(1, table.size)

            val colLists = List(headers.size) { mutableListOf<Double?>() }
            for (row in dataRows) {
                for (colIdx in headers.indices) {
                    val cellVal = row.getOrNull(colIdx)?.toDoubleOrNull()
                    colLists[colIdx].add(cellVal)
                }
            }

            val columnsMap = headers.mapIndexed { idx, header -> header to colLists[idx].toList() }.toMap()
            val parsed = ParsedData(headers, columnsMap)

            val xCol = if (headers.isNotEmpty()) headers[0] else ""
            val yCol = if (headers.size > 1) headers[1] else xCol

            _uiState.update {
                val defaultX = if (headers.contains(it.selectedXCol)) it.selectedXCol else xCol
                val defaultY = if (headers.contains(it.selectedYCol)) it.selectedYCol else yCol
                val validYCols = it.selectedYCols.filter { col -> headers.contains(col) && col != defaultX }
                val finalYCols = validYCols.ifEmpty { if (defaultY.isNotEmpty() && defaultY != defaultX) listOf(defaultY) else emptyList() }
                it.copy(
                    parsedData = parsed,
                    headers = headers,
                    selectedXCol = defaultX,
                    selectedYCol = defaultY,
                    selectedYCols = finalYCols,
                    parseError = null
                )
            }
        } catch (e: Exception) {
            _uiState.update { it.copy(parseError = e.message ?: "解析失败", parsedData = null, headers = emptyList()) }
        }
    }

    fun calculateRegression() {
        val state = _uiState.value
        val parsed = state.parsedData ?: return
        val xCol = state.selectedXCol
        val yCols = state.selectedYCols.ifEmpty { if (state.selectedYCol.isNotEmpty()) listOf(state.selectedYCol) else emptyList() }

        if (yCols.isEmpty()) {
            _uiState.update { it.copy(parseError = "未选择任何因变量 Y。", regressionResult = null, regressionResults = emptyMap()) }
            return
        }

        val rawX = parsed.columns[xCol] ?: return
        val resultsMap = mutableMapOf<String, RegressionResult>()

        try {
            for (yCol in yCols) {
                val rawY = parsed.columns[yCol] ?: continue
                val cleanXList = mutableListOf<Double>()
                val cleanYList = mutableListOf<Double>()

                for (i in 0 until minOf(rawX.size, rawY.size)) {
                    val xi = rawX[i]
                    val yi = rawY[i]
                    if (xi != null && yi != null && !xi.isNaN() && !yi.isNaN()) {
                        cleanXList.add(xi)
                        cleanYList.add(yi)
                    }
                }

                val minPoints = if (state.selectedModel == ModelType.QUADRATIC) 4 else 3
                if (cleanXList.size >= minPoints) {
                    val xArr = cleanXList.toDoubleArray()
                    val yArr = cleanYList.toDoubleArray()
                    val result = RegressionSolver.fit(xArr, yArr, state.selectedModel)
                    resultsMap[yCol] = result
                }
            }

            if (resultsMap.isEmpty()) {
                throw IllegalArgumentException("没有找到足够的成对数值数据进行拟合（模型至少需要 ${if (state.selectedModel == ModelType.QUADRATIC) 4 else 3} 个有效点）。")
            }

            _uiState.update {
                it.copy(
                    regressionResults = resultsMap,
                    regressionResult = resultsMap.values.firstOrNull(),
                    parseError = null
                )
            }
        } catch (e: Exception) {
            _uiState.update { it.copy(parseError = e.message ?: "回归拟合错误", regressionResult = null, regressionResults = emptyMap()) }
        }
    }

    fun calculatePrediction() {
        val state = _uiState.value
        val fitRes = state.regressionResult ?: return
        val xInput = state.predictionXInput

        val xVal = xInput.toDoubleOrNull()
        if (xVal == null) {
            _uiState.update { it.copy(predictionError = "请输入有效的数值 X。") }
            return
        }

        try {
            val pred = RegressionSolver.predictSingle(fitRes, xVal)
            _uiState.update { it.copy(predictionResult = pred, predictionError = null) }
        } catch (e: Exception) {
            _uiState.update { it.copy(predictionError = e.message ?: "预测计算错误", predictionResult = null) }
        }
    }

    fun runOcr(context: Context, uri: Uri) {
        _uiState.update { it.copy(isOcrRunning = true, ocrError = null) }

        viewModelScope.launch {
            try {
                val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
                val image = InputImage.fromFilePath(context, uri)
                recognizer.process(image)
                    .addOnSuccessListener { visionText ->
                        val ocrItems = mutableListOf<OcrItem>()
                        for (block in visionText.textBlocks) {
                            for (line in block.lines) {
                                for (element in line.elements) {
                                    val text = element.text
                                    val box = element.boundingBox
                                    if (box != null) {
                                        val cx = box.centerX().toFloat()
                                        val cy = box.centerY().toFloat()
                                        val h = box.height().toFloat()
                                        ocrItems.add(OcrItem(text, cx, cy, h))
                                    }
                                }
                            }
                        }

                        val tsvText = TableReconstructor.reconstruct(ocrItems)
                        if (tsvText.isNotEmpty()) {
                            val lines = tsvText.split("\n").map { it.trim() }.filter { it.isNotEmpty() }
                            val newTableData = lines.map { line ->
                                line.split("\t").map { it.trim() }
                            }
                            _uiState.update {
                                it.copy(
                                    tableData = newTableData,
                                    isOcrRunning = false,
                                    ocrError = null
                                )
                            }
                            parseData() // Re-parse parsed OCR data automatically
                        } else {
                            _uiState.update {
                                it.copy(
                                    isOcrRunning = false,
                                    ocrError = "未能在图片中识别出任何有效的文本表格数据。"
                                )
                            }
                        }
                    }
                    .addOnFailureListener { e ->
                        _uiState.update {
                            it.copy(
                                isOcrRunning = false,
                                ocrError = e.message ?: "OCR 文字识别失败。"
                            )
                        }
                    }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isOcrRunning = false,
                        ocrError = e.message ?: "处理图片或初始化识别引擎失败。"
                    )
                }
            }
        }
    }
}
