package app.nairavoice.nairaeye

import android.content.Context
import android.graphics.Bitmap
import org.tensorflow.lite.DataType
import org.tensorflow.lite.Interpreter
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel

/**
 * Runs the MobileNetV3 note model fully on the device, either the float16
 * export (float input and output) or the int8 export (uint8 input and output). No image ever
 * leaves the phone. The model and labels ship in assets once trained
 * (ml/naira_eye); until then [load] returns null and the screen says so.
 */
class NoteClassifier private constructor(
    private val interpreter: Interpreter,
    private val labels: List<Denomination>,
) : AutoCloseable {
    private val floatModel = interpreter.getInputTensor(0).dataType() == DataType.FLOAT32
    private val input: ByteBuffer =
        ByteBuffer
            .allocateDirect(INPUT_SIZE * INPUT_SIZE * 3 * if (floatModel) 4 else 1)
            .order(ByteOrder.nativeOrder())
    private val byteOutput = Array(1) { ByteArray(labels.size) }
    private val floatOutput = Array(1) { FloatArray(labels.size) }
    private val pixels = IntArray(INPUT_SIZE * INPUT_SIZE)

    fun classify(frame: Bitmap): Prediction {
        val scaled = Bitmap.createScaledBitmap(frame, INPUT_SIZE, INPUT_SIZE, true)
        scaled.getPixels(pixels, 0, INPUT_SIZE, 0, 0, INPUT_SIZE, INPUT_SIZE)
        input.rewind()
        for (pixel in pixels) {
            // MobileNetV3 does its own scaling, so both model types take 0 to 255.
            for (channel in intArrayOf(pixel shr 16 and 0xFF, pixel shr 8 and 0xFF, pixel and 0xFF)) {
                if (floatModel) input.putFloat(channel.toFloat()) else input.put(channel.toByte())
            }
        }
        input.rewind()
        val scores =
            if (floatModel) {
                interpreter.run(input, floatOutput)
                floatOutput[0].toList()
            } else {
                interpreter.run(input, byteOutput)
                byteOutput[0].map { (it.toInt() and 0xFF) / 255f }
            }
        val best = scores.indices.maxBy { scores[it] }
        return Prediction(labels[best], scores[best])
    }

    override fun close() = interpreter.close()

    companion object {
        const val INPUT_SIZE = 224
        const val MODEL_FILE = "naira_eye.tflite"
        const val LABELS_FILE = "naira_eye_labels.txt"

        fun load(context: Context): NoteClassifier? =
            runCatching {
                val labels =
                    context.assets
                        .open(LABELS_FILE)
                        .bufferedReader()
                        .readLines()
                        .filter { it.isNotBlank() }
                        .map(Denomination::fromLabel)
                NoteClassifier(Interpreter(mapModel(context), Interpreter.Options().setNumThreads(2)), labels)
            }.getOrNull()

        private fun mapModel(context: Context): MappedByteBuffer =
            context.assets.openFd(MODEL_FILE).use { fd ->
                FileInputStream(fd.fileDescriptor).channel.use { channel ->
                    channel.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.declaredLength)
                }
            }
    }
}
