package com.example.linearregressionapp.ui.main

import android.content.Context
import android.net.Uri
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.horizontalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation3.runtime.NavKey
import com.example.linearregressionapp.*
import kotlinx.coroutines.launch
import java.io.File
import java.io.FileOutputStream
import java.io.IOException

// Helper function to create temporary URI for camera capture
private fun createTempImageUri(context: Context): Uri {
    val tempFile = File.createTempFile("ocr_camera_", ".jpg", context.cacheDir).apply {
        createNewFile()
        deleteOnExit()
    }
    return FileProvider.getUriForFile(
        context,
        "${context.packageName}.fileprovider",
        tempFile
    )
}

// Function to export chart as standard high-resolution image
private fun exportChart(context: Context, state: MainScreenUiState): String {
    val width = 1200
    val height = 1200
    val bitmap = android.graphics.Bitmap.createBitmap(width, height, android.graphics.Bitmap.Config.ARGB_8888)
    val canvas = android.graphics.Canvas(bitmap)

    val primaryRes = state.regressionResult ?: throw IllegalStateException("没有找到有效的回归分析拟合结果进行图表导出。")

    // Scientific style: light theme (white background)
    ChartRenderer.drawChart(canvas, width, height, primaryRes, isDarkTheme = false, 
        showEquation = state.showEquationOnExport, 
        showRSquared = state.showRSquaredOnExport,
        showPoints = state.showPointsOnPlot,
        showLine = state.showLineOnPlot,
        pointColorHex = state.pointColorHex,
        lineColorHex = state.lineColorHex,
        results = state.regressionResults,
        xColName = state.selectedXCol,
        yColName = state.selectedYCol,
        lineStyle = state.lineStyle
    )

    val displayName = "Regression_Chart_${System.currentTimeMillis()}.png"

    try {
        val resolver = context.contentResolver
        val contentValues = android.content.ContentValues().apply {
            put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, displayName)
            put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "image/png")
            if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.Q) {
                put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH, android.os.Environment.DIRECTORY_PICTURES + "/LinearRegression")
                put(android.provider.MediaStore.MediaColumns.IS_PENDING, 1)
            }
        }

        val imageUri = resolver.insert(android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI, contentValues)
        if (imageUri != null) {
            resolver.openOutputStream(imageUri).use { out ->
                if (out != null) {
                    bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, out)
                }
            }
            if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.Q) {
                contentValues.clear()
                contentValues.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 0)
                resolver.update(imageUri, contentValues, null, null)
            }
            return "图表已成功保存至系统相册！"
        }
    } catch (e: Exception) {
        // Fallback for permission errors on older SDKs
        val fileDir = context.getExternalFilesDir(android.os.Environment.DIRECTORY_PICTURES)
        if (fileDir != null) {
            val file = File(fileDir, displayName)
            FileOutputStream(file).use { out ->
                bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, out)
            }
            return "已保存至应用私有目录: ${file.absolutePath}"
        }
    }
    throw IOException("保存失败：未能在存储中创建文件。")
}

@Composable
fun MainScreen(
    onItemClick: (NavKey) -> Unit,
    modifier: Modifier = Modifier,
    viewModel: MainScreenViewModel = viewModel { MainScreenViewModel() },
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Pick media launcher
    val pickMediaLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) {
            viewModel.runOcr(context, uri)
        }
    }

    // Take photo launcher
    var tempPhotoUri by remember { mutableStateOf<Uri?>(null) }
    val takePhotoLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.TakePicture()
    ) { success ->
        if (success) {
            tempPhotoUri?.let { uri ->
                viewModel.runOcr(context, uri)
            }
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        // Header with gradient branding
        HeaderSection()

        // Tab selection row
        TabRow(
            selectedTabIndex = state.activeTab,
            containerColor = MaterialTheme.colorScheme.surfaceVariant,
            contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.clip(RoundedCornerShape(bottomStart = 12.dp, bottomEnd = 12.dp))
        ) {
            Tab(
                selected = state.activeTab == 0,
                onClick = { viewModel.setActiveTab(0) },
                text = { Text("数据输入", fontWeight = FontWeight.Bold) },
                icon = { Icon(Icons.Default.Add, contentDescription = null) }
            )
            Tab(
                selected = state.activeTab == 1,
                onClick = { viewModel.setActiveTab(1) },
                text = { Text("图表与指标", fontWeight = FontWeight.Bold) },
                icon = { Icon(Icons.Default.Info, contentDescription = null) }
            )
            Tab(
                selected = state.activeTab == 2,
                onClick = { viewModel.setActiveTab(2) },
                text = { Text("数值预测", fontWeight = FontWeight.Bold) },
                icon = { Icon(Icons.Default.PlayArrow, contentDescription = null) }
            )
        }

        // Tab Content
        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .padding(top = 12.dp)
        ) {
            when (state.activeTab) {
                0 -> DataInputTab(
                    state = state,
                    viewModel = viewModel,
                    onPickPhoto = {
                        pickMediaLauncher.launch(
                            PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)
                        )
                    },
                    onTakePhoto = {
                        try {
                            val uri = createTempImageUri(context)
                            tempPhotoUri = uri
                            takePhotoLauncher.launch(uri)
                        } catch (e: Exception) {
                            Toast.makeText(context, "无法启动相机: ${e.message}", Toast.LENGTH_SHORT).show()
                        }
                    }
                )
                1 -> FittingChartTab(
                    state = state,
                    viewModel = viewModel,
                    onExportChart = {
                        if (state.regressionResult != null) {
                            scope.launch {
                                try {
                                    val msg = exportChart(context, state)
                                    Toast.makeText(context, msg, Toast.LENGTH_LONG).show()
                                } catch (e: Exception) {
                                    Toast.makeText(context, "导出失败: ${e.message}", Toast.LENGTH_LONG).show()
                                }
                            }
                        }
                    }
                )
                2 -> PredictionTab(
                    state = state,
                    viewModel = viewModel
                )
            }
        }
    }
}

@Composable
fun HeaderSection() {
    val gradient = Brush.horizontalGradient(
        colors = listOf(
            MaterialTheme.colorScheme.primary,
            MaterialTheme.colorScheme.tertiary
        )
    )
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .background(gradient)
            .padding(vertical = 16.dp, horizontal = 20.dp)
    ) {
        Column {
            Row(
                verticalAlignment = Alignment.Bottom,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = "回归分析求解器",
                    color = Color.White,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.ExtraBold
                )
                Text(
                    text = "Designed by 攸宁",
                    color = Color.White.copy(alpha = 0.7f),
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Normal,
                    modifier = Modifier.padding(bottom = 3.dp)
                )
            }
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = "智能表格OCR提取与多模型曲线拟合",
                color = Color.White.copy(alpha = 0.8f),
                fontSize = 12.sp
            )
        }
    }
}

@Composable
fun DataInputTab(
    state: MainScreenUiState,
    viewModel: MainScreenViewModel,
    onPickPhoto: () -> Unit,
    onTakePhoto: () -> Unit
) {
    val scrollState = rememberScrollState()
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
            .verticalScroll(scrollState)
    ) {
        // OCR Operations Card
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f))
        ) {
            Column(modifier = Modifier.padding(12.dp)) {
                Text("智能图像数据识别 (OCR)", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = onTakePhoto,
                        modifier = Modifier.weight(1f),
                        contentPadding = PaddingValues(vertical = 10.dp)
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("拍摄表格图片")
                    }
                    Button(
                        onClick = onPickPhoto,
                        modifier = Modifier.weight(1f),
                        contentPadding = PaddingValues(vertical = 10.dp)
                    ) {
                        Icon(Icons.Default.Info, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("相册选取")
                    }
                }

                if (state.isOcrRunning) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.Center,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("正在进行本地 OCR 表格智能识别...", fontSize = 12.sp, color = MaterialTheme.colorScheme.primary)
                    }
                }

                state.ocrError?.let { err ->
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(err, color = MaterialTheme.colorScheme.error, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Editable Data Grid
        EditableDataTable(
            tableData = state.tableData,
            onCellChanged = { row, col, value -> viewModel.updateTableCell(row, col, value) },
            onAddRow = { viewModel.addTableRow() },
            onRemoveRow = { viewModel.removeTableRow() },
            onAddCol = { viewModel.addTableCol() },
            onRemoveCol = { viewModel.removeTableCol() },
            modifier = Modifier.height(250.dp)
        )

        Spacer(modifier = Modifier.height(8.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            OutlinedButton(
                onClick = { viewModel.loadDemoData() }
            ) {
                Icon(Icons.Default.Info, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(modifier = Modifier.width(4.dp))
                Text("加载示例数据")
            }
            Button(
                onClick = { viewModel.parseData() },
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.secondary)
            ) {
                Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(16.dp))
                Spacer(modifier = Modifier.width(4.dp))
                Text("解析输入数据")
            }
        }

        state.parseError?.let { err ->
            Spacer(modifier = Modifier.height(8.dp))
            Text(err, color = MaterialTheme.colorScheme.error, fontSize = 13.sp, fontWeight = FontWeight.Bold)
        }



        // Configuration card when parsed successfully
        state.parsedData?.let { parsed ->
            Spacer(modifier = Modifier.height(12.dp))
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("拟合参数配置", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.primary)
                    Spacer(modifier = Modifier.height(12.dp))

                    // Column dropdown selections
                    SimpleDropdown(
                        label = "自变量 (X) 数据列",
                        selectedOption = state.selectedXCol,
                        options = state.headers,
                        onOptionSelected = { viewModel.onXColSelected(it) }
                    )

                    Text(
                        text = "因变量 (Y) 数据列 (支持多选)",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(8.dp))
                            .padding(8.dp)
                    ) {
                        parsed.headers.filter { it != state.selectedXCol }.forEach { col ->
                            val isChecked = state.selectedYCols.contains(col)
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { viewModel.toggleYColSelected(col) }
                                    .padding(vertical = 4.dp)
                            ) {
                                Checkbox(
                                    checked = isChecked,
                                    onCheckedChange = { viewModel.toggleYColSelected(col) }
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text(text = col, fontSize = 14.sp)
                            }
                        }
                    }
                    Spacer(modifier = Modifier.height(8.dp))

                    // Model dropdown selection
                    SimpleDropdown(
                        label = "拟合回归模型",
                        selectedOption = state.selectedModel.label,
                        options = ModelType.values().map { it.label },
                        onOptionSelected = { label ->
                            val model = ModelType.values().first { it.label == label }
                            viewModel.onModelSelected(model)
                        }
                    )

                    Spacer(modifier = Modifier.height(16.dp))

                    Button(
                        onClick = {
                            viewModel.calculateRegression()
                            if (viewModel.uiState.value.regressionResult != null) {
                                viewModel.setActiveTab(1) // Auto navigate to plot tab on success
                            }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary)
                    ) {
                        Icon(Icons.Default.PlayArrow, contentDescription = null)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("开始回归分析拟合")
                    }
                }
            }
        }
        Spacer(modifier = Modifier.height(24.dp))
    }
}

@Composable
fun FittingChartTab(
    state: MainScreenUiState,
    viewModel: MainScreenViewModel,
    onExportChart: () -> Unit
) {
    val result = state.regressionResult
    if (result == null) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Icon(
                    imageVector = Icons.Default.Warning,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f),
                    modifier = Modifier.size(64.dp)
                )
                Spacer(modifier = Modifier.height(12.dp))
                Text(
                    "暂未拟合结果",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    "请先在“数据输入”页面完成数据解析与模型拟合。",
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
                    textAlign = androidx.compose.ui.text.style.TextAlign.Center
                )
                Spacer(modifier = Modifier.height(16.dp))
                Button(onClick = { viewModel.setActiveTab(0) }) {
                    Text("转到数据输入")
                }
            }
        }
        return
    }

    val scrollState = rememberScrollState()
    val isDarkTheme = isSystemInDarkTheme()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
            .verticalScroll(scrollState)
    ) {
        // Live chart Canvas
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(1f)
                .clip(RoundedCornerShape(12.dp))
                .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(12.dp))
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                drawIntoCanvas { canvas ->
                    ChartRenderer.drawChart(
                        canvas.nativeCanvas,
                        size.width.toInt(),
                        size.height.toInt(),
                        result,
                        isDarkTheme = isDarkTheme,
                        showEquation = state.showEquationOnExport,
                        showRSquared = state.showRSquaredOnExport,
                        showPoints = state.showPointsOnPlot,
                        showLine = state.showLineOnPlot,
                        pointColorHex = state.pointColorHex,
                        lineColorHex = state.lineColorHex,
                        results = state.regressionResults,
                        xColName = state.selectedXCol,
                        yColName = state.selectedYCol,
                        lineStyle = state.lineStyle
                    )
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Export Actions Box
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp)) {
                Text("图表导出与分享", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Checkbox(
                        checked = state.showEquationOnExport,
                        onCheckedChange = { viewModel.updateShowEquationOnExport(it) }
                    )
                    Text("在图表上添加拟合方程", fontSize = 13.sp)
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Checkbox(
                        checked = state.showRSquaredOnExport,
                        onCheckedChange = { viewModel.updateShowRSquaredOnExport(it) }
                    )
                    Text("在图表上添加决定系数 (R²)", fontSize = 13.sp)
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Checkbox(
                        checked = state.showPointsOnPlot,
                        onCheckedChange = { viewModel.updateShowPointsOnPlot(it) }
                    )
                    Text("显示数据点", fontSize = 13.sp)
                    Spacer(modifier = Modifier.width(16.dp))
                    Checkbox(
                        checked = state.showLineOnPlot,
                        onCheckedChange = { viewModel.updateShowLineOnPlot(it) }
                    )
                    Text("显示拟合线", fontSize = 13.sp)
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("散点颜色: ", fontSize = 13.sp)
                    val pointColors = listOf(
                        "薰衣草紫" to "#a78bfa",
                        "天空湛蓝" to "#3b82f6",
                        "翡翠嫩绿" to "#10b981",
                        "曜石深灰" to "#4b5563"
                    )
                    SimpleDropdown(
                        label = "",
                        selectedOption = pointColors.find { it.second == state.pointColorHex }?.first ?: "默认",
                        options = pointColors.map { it.first },
                        onOptionSelected = { name -> viewModel.updatePointColorHex(pointColors.find { it.first == name }?.second ?: "") }
                    )
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("线条颜色: ", fontSize = 13.sp)
                    val lineColors = listOf(
                        "极光青色" to "#06b6d4",
                        "森林翠绿" to "#16a34a",
                        "皇家深紫" to "#8b5cf6",
                        "烈焰火红" to "#ef4444"
                    )
                    SimpleDropdown(
                        label = "",
                        selectedOption = lineColors.find { it.second == state.lineColorHex }?.first ?: "默认",
                        options = lineColors.map { it.first },
                        onOptionSelected = { name -> viewModel.updateLineColorHex(lineColors.find { it.first == name }?.second ?: "") }
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("线条线型: ", fontSize = 13.sp)
                    val lineStyles = listOf(
                        "实线 ──" to "solid",
                        "虚线 ┈┈" to "dashed",
                        "点划线 ─·─" to "dashdot",
                        "细点线 ····" to "dotted"
                    )
                    SimpleDropdown(
                        label = "",
                        selectedOption = lineStyles.find { it.second == state.lineStyle }?.first ?: "实线 ──",
                        options = lineStyles.map { it.first },
                        onOptionSelected = { name -> viewModel.updateLineStyle(lineStyles.find { it.first == name }?.second ?: "solid") }
                    )
                }
                Spacer(modifier = Modifier.height(12.dp))
                Button(
                    onClick = onExportChart,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(Icons.Default.Check, contentDescription = null)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("保存图表至手机相册")
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Detailed Fitting Metrics Cards
        Text("回归分析指标报告", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.primary)
        Spacer(modifier = Modifier.height(8.dp))

        // Equation Card
        MetricItemCard(
            title = "拟合回归方程",
            value = getEquationText(result)
        )

        // Intercept & Slope Cards
        if (result.modelType == ModelType.SPLINE) {
            MetricItemCard(
                title = "全局拟合参数说明",
                value = "三次样条插值属于分段插值模型，无全局斜率或截距参数。"
            )
        } else if (result.modelType == ModelType.QUADRATIC) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Box(modifier = Modifier.weight(1f)) {
                    MetricItemCard("二次项系数 a", String.format(java.util.Locale.US, "%.5f", result.a))
                }
                Box(modifier = Modifier.weight(1f)) {
                    MetricItemCard("一次项系数 b", String.format(java.util.Locale.US, "%.5f", result.b))
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Box(modifier = Modifier.weight(1f)) {
                    MetricItemCard("常数项(截距) c", String.format(java.util.Locale.US, "%.5f", result.c))
                }
                Box(modifier = Modifier.weight(1f)) {
                    Spacer(modifier = Modifier.fillMaxWidth())
                }
            }
        } else {
            val slopeLabel = when (result.modelType) {
                ModelType.POWER -> "幂指数 b (斜率)"
                ModelType.EXPONENTIAL -> "指数系数 b (斜率)"
                else -> "斜率 a"
            }
            val interceptLabel = when (result.modelType) {
                ModelType.POWER, ModelType.EXPONENTIAL -> "系数 a (截距)"
                else -> "截距 b"
            }
            val slopeVal = when (result.modelType) {
                ModelType.POWER, ModelType.EXPONENTIAL -> result.b
                else -> result.a
            }
            val interceptVal = when (result.modelType) {
                ModelType.POWER, ModelType.EXPONENTIAL -> result.a
                else -> result.b
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Box(modifier = Modifier.weight(1f)) {
                    MetricItemCard(slopeLabel, String.format(java.util.Locale.US, "%.5f", slopeVal))
                }
                Box(modifier = Modifier.weight(1f)) {
                    MetricItemCard(interceptLabel, String.format(java.util.Locale.US, "%.5f", interceptVal))
                }
            }
        }

        // R2 & Pearson r Card
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("决定系数 R²", String.format(java.util.Locale.US, "%.5f", result.rSquared))
            }
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("相关系数 r", String.format(java.util.Locale.US, "%.5f", result.rValue))
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("校正 R² (Adj R²)", String.format(java.util.Locale.US, "%.5f", result.adjRSquared))
            }
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("显著性 p 值", String.format(java.util.Locale.US, "%.5g", result.pValue))
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("残差标准差 S_err", String.format(java.util.Locale.US, "%.5f", result.sErr))
            }
            Box(modifier = Modifier.weight(1f)) {
                MetricItemCard("样本容量 N", result.n.toString())
            }
        }

        Spacer(modifier = Modifier.height(24.dp))
    }
}

@Composable
fun MetricItemCard(title: String, value: String) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.4f))
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Text(title, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f))
            Spacer(modifier = Modifier.height(2.dp))
            Text(value, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        }
    }
}

private fun getEquationText(res: RegressionResult): String {
    return when (res.modelType) {
        ModelType.LINEAR -> String.format(java.util.Locale.US, "y = %.4f * x + %.4f", res.a, res.b)
        ModelType.LOGARITHMIC -> String.format(java.util.Locale.US, "y = %.4f * ln(x) + %.4f", res.a, res.b)
        ModelType.EXPONENTIAL -> String.format(java.util.Locale.US, "y = %.4f * e^(%.4f * x)", res.a, res.b)
        ModelType.POWER -> String.format(java.util.Locale.US, "y = %.4f * x^(%.4f)", res.a, res.b)
        ModelType.QUADRATIC -> String.format(java.util.Locale.US, "y = %.4f * x² + %.4f * x + %.4f", res.a, res.b, res.c)
        ModelType.SPLINE -> "三次样条插值 (分段曲线)"
    }
}

@Composable
fun PredictionTab(
    state: MainScreenUiState,
    viewModel: MainScreenViewModel
) {
    val result = state.regressionResult
    if (result == null) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Icon(
                    imageVector = Icons.Default.Warning,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f),
                    modifier = Modifier.size(64.dp)
                )
                Spacer(modifier = Modifier.height(12.dp))
                Text(
                    "暂未拟合结果",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    "请先在“数据输入”页面完成数据拟合，然后才能进行数值预测。",
                    fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
                    textAlign = androidx.compose.ui.text.style.TextAlign.Center
                )
                Spacer(modifier = Modifier.height(16.dp))
                Button(onClick = { viewModel.setActiveTab(0) }) {
                    Text("转到数据输入")
                }
            }
        }
        return
    }

    val scrollState = rememberScrollState()
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp)
            .verticalScroll(scrollState)
    ) {
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("因变量 X 预测", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.primary)
                Spacer(modifier = Modifier.height(8.dp))
                Text("拟合方程: ${getEquationText(result)}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(modifier = Modifier.height(12.dp))

                OutlinedTextField(
                    value = state.predictionXInput,
                    onValueChange = { viewModel.updatePredictionX(it) },
                    label = { Text("输入自变量 (X) 的预测点数值") },
                    modifier = Modifier.fillMaxWidth(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    singleLine = true
                )

                Spacer(modifier = Modifier.height(16.dp))

                Button(
                    onClick = { viewModel.calculatePrediction() },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("计算 95% 置信度预测值")
                }

                state.predictionError?.let { err ->
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(err, color = MaterialTheme.colorScheme.error, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                }
            }
        }

        state.predictionResult?.let { pred ->
            Spacer(modifier = Modifier.height(16.dp))
            Text("预测结果报告", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.primary)
            Spacer(modifier = Modifier.height(8.dp))

            MetricItemCard(
                title = "因变量预测值 ŷ",
                value = String.format(java.util.Locale.US, "%.5f", pred.prediction)
            )

            MetricItemCard(
                title = "95% 均值置信区间 (Confidence Interval for Mean)",
                value = String.format(
                    java.util.Locale.US,
                    "[ %.5f, %.5f ]  (SE_fit = %.5f)",
                    pred.ciLower,
                    pred.ciUpper,
                    pred.seFit
                )
            )

            MetricItemCard(
                title = "95% 单值预测区间 (Prediction Interval for Single Obs)",
                value = String.format(
                    java.util.Locale.US,
                    "[ %.5f, %.5f ]  (SE_pred = %.5f)",
                    pred.piLower,
                    pred.piUpper,
                    pred.sePred
                )
            )
        }
        Spacer(modifier = Modifier.height(24.dp))
    }
}

@Composable
fun SimpleDropdown(
    label: String,
    selectedOption: String,
    options: List<String>,
    onOptionSelected: (String) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp)
    ) {
        OutlinedTextField(
            value = selectedOption,
            onValueChange = {},
            readOnly = true,
            label = { Text(label) },
            modifier = Modifier.fillMaxWidth(),
            trailingIcon = {
                IconButton(onClick = { expanded = true }) {
                    Icon(imageVector = Icons.Default.ArrowDropDown, contentDescription = null)
                }
            }
        )
        // Overlay invisible button to make textfield clickable
        Button(
            onClick = { expanded = true },
            colors = ButtonDefaults.buttonColors(containerColor = Color.Transparent),
            modifier = Modifier.matchParentSize()
        ) {}
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false }
        ) {
            options.forEach { option ->
                DropdownMenuItem(
                    text = { Text(option) },
                    onClick = {
                        onOptionSelected(option)
                        expanded = false
                    }
                )
            }
        }
    }
}

@Composable
fun DataTable(
    parsedData: ParsedData,
    modifier: Modifier = Modifier
) {
    val headers = parsedData.headers
    val columns = parsedData.columns
    val numRows = columns.values.firstOrNull()?.size ?: 0

    Column(
        modifier = modifier
            .fillMaxWidth()
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(8.dp))
            .clip(RoundedCornerShape(8.dp))
            .background(MaterialTheme.colorScheme.surface)
    ) {
        // Table Header
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(MaterialTheme.colorScheme.surfaceVariant)
                .padding(vertical = 8.dp)
        ) {
            headers.forEach { header ->
                Text(
                    text = header,
                    modifier = Modifier
                        .weight(1f)
                        .padding(horizontal = 8.dp),
                    fontWeight = FontWeight.Bold,
                    fontSize = 13.sp,
                    textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        // Table Rows (Scrollable)
        val scrollState = rememberScrollState()
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 200.dp)
                .verticalScroll(scrollState)
        ) {
            Column {
                for (rowIdx in 0 until numRows) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 6.dp)
                            .background(
                                if (rowIdx % 2 == 0) Color.Transparent 
                                else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.2f)
                            ),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        headers.forEach { header ->
                            val value = columns[header]?.getOrNull(rowIdx)
                            val valueStr = if (value != null) String.format(java.util.Locale.US, "%.4f", value) else ""
                            Text(
                                text = valueStr,
                                modifier = Modifier
                                    .weight(1f)
                                    .padding(horizontal = 8.dp),
                                fontSize = 12.sp,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                        }
                    }
                    HorizontalDivider(
                        color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.3f),
                        thickness = 1.dp
                    )
                }
            }
        }
    }
}

@Composable
fun EditableDataTable(
    tableData: List<List<String>>,
    onCellChanged: (Int, Int, String) -> Unit,
    onAddRow: () -> Unit,
    onRemoveRow: () -> Unit,
    onAddCol: () -> Unit,
    onRemoveCol: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
    ) {
        Column(modifier = Modifier.padding(8.dp)) {
            Text("数据输入表格", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = MaterialTheme.colorScheme.primary)
            Spacer(modifier = Modifier.height(8.dp))
            
            // Action buttons
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    OutlinedButton(onClick = onAddRow, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)) {
                        Text("增加一行", fontSize = 12.sp)
                    }
                    OutlinedButton(onClick = onRemoveRow, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)) {
                        Text("删除末行", fontSize = 12.sp)
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    OutlinedButton(onClick = onAddCol, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)) {
                        Text("增加一列", fontSize = 12.sp)
                    }
                    OutlinedButton(onClick = onRemoveCol, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp)) {
                        Text("删除末列", fontSize = 12.sp)
                    }
                }
            }
            Spacer(modifier = Modifier.height(8.dp))
            
            // Grid
            Box(modifier = Modifier.weight(1f).fillMaxWidth().border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha=0.5f))) {
                val scrollStateX = rememberScrollState()
                val scrollStateY = rememberScrollState()
                
                Column(modifier = Modifier.verticalScroll(scrollStateY).horizontalScroll(scrollStateX)) {
                    tableData.forEachIndexed { rIdx, row ->
                        Row(modifier = Modifier.background(if (rIdx == 0) MaterialTheme.colorScheme.surfaceVariant else Color.Transparent)) {
                            row.forEachIndexed { cIdx, cellValue ->
                                val isHeader = rIdx == 0
                                Box(modifier = Modifier
                                    .width(80.dp)
                                    .border(0.5.dp, MaterialTheme.colorScheme.outline.copy(alpha=0.2f))
                                    .padding(4.dp)) {
                                    androidx.compose.foundation.text.BasicTextField(
                                        value = cellValue,
                                        onValueChange = { onCellChanged(rIdx, cIdx, it) },
                                        textStyle = androidx.compose.ui.text.TextStyle(
                                            color = if (isSystemInDarkTheme()) Color.White else Color.Black,
                                            fontWeight = if (isHeader) FontWeight.Bold else FontWeight.Normal,
                                            fontSize = 13.sp,
                                            textAlign = androidx.compose.ui.text.style.TextAlign.Center
                                        ),
                                        modifier = Modifier.fillMaxWidth(),
                                        singleLine = true
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
