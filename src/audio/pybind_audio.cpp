#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "portaudio_stream.h"

namespace py = pybind11;

/**
 * @brief Pythonバインディング: AudioStream
 * 
 * Task 4.2: PortAudio統合とリスナー収音
 */

PYBIND11_MODULE(audio_module, m) {
    m.doc() = "Phase 4: AudioStream module for real-time audio output using PortAudio";
    
    py::class_<AudioStream>(m, "AudioStream")
        .def(py::init<int, int>(),
             "Initialize AudioStream",
             py::arg("sample_rate") = 48000,
             py::arg("frames_per_buffer") = 256)
        .def("start", &AudioStream::start,
             "Start audio stream")
        .def("stop", &AudioStream::stop,
             "Stop audio stream")
        .def("is_active", &AudioStream::is_active,
             "Check if audio stream is active")
        .def("set_listener_position", &AudioStream::set_listener_position,
             "Set listener position in grid coordinates",
             py::arg("x"), py::arg("y"), py::arg("z"))
        .def("register_pressure_field", &AudioStream::register_pressure_field,
             "Register pressure field from FDTD solver (CUDA device memory pointer)",
             py::arg("d_pressure"), py::arg("nx"), py::arg("ny"), py::arg("nz"))
        .def("register_pressure_field_ptr_handle", &AudioStream::register_pressure_field_ptr_handle,
             "Register pressure pointer handle that tracks swaps",
             py::arg("pressure_ptr_handle"), py::arg("nx"), py::arg("ny"), py::arg("nz"))
        .def("push_pressure_sample", &AudioStream::push_pressure_sample,
             "Enqueue a single pressure sample (host value)",
             py::arg("pressure_value"))
        .def("push_pressure_samples", &AudioStream::push_pressure_samples,
             "Enqueue multiple pressure samples (host values)",
             py::arg("pressure_values"))
        .def("capture_listener_sample", &AudioStream::capture_listener_sample,
             "Copy current listener pressure from device and enqueue it");
}

