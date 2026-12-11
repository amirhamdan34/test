"""Hikrobot USB3 Vision and GigE acquisition via the installed MVS SDK."""
from ctypes import POINTER, c_ubyte, cast, string_at
from importlib import import_module
import os
from pathlib import Path
import sys

from PIL import Image


def load_sdk():
    development = Path(os.environ.get(
        'MVCAM_COMMON_RUNENV', r'C:\Program Files (x86)\MVS\Development'))
    bindings = development / 'Samples' / 'Python' / 'MvImport'
    if not (bindings / 'MvCameraControl_class.py').is_file():
        raise OSError('Hikrobot MVS Python SDK bulunamadı. MVS Development ve Python örneklerini kurun.')
    sys.path.insert(0, str(bindings))
    try:
        return import_module('MvCameraControl_class')
    except (ImportError, OSError) as exc:
        raise OSError(f'Hikrobot MVS SDK yüklenemedi: {exc}') from exc
    finally:
        sys.path.pop(0)


def check(result, action):
    if result:
        raise OSError(f'Hikrobot: {action} başarısız (0x{result & 0xffffffff:08X}).')


class HikrobotCamera:
    def __init__(self):
        self.sdk = load_sdk()
        self.camera = self.sdk.MvCamera()
        self.initialized = self.created = self.opened = self.grabbing = False
        self.rgb_buffer = None

    def open(self, index):
        sdk, camera = self.sdk, self.camera
        check(sdk.MvCamera.MV_CC_Initialize(), 'SDK başlatma')
        self.initialized = True
        devices = sdk.MV_CC_DEVICE_INFO_LIST()
        check(sdk.MvCamera.MV_CC_EnumDevices(sdk.MV_GIGE_DEVICE | sdk.MV_USB_DEVICE, devices),
              'kamera arama')
        if not devices.nDeviceNum:
            raise OSError('Hikrobot kamera bulunamadı. USB/GigE bağlantısını kontrol edin.')
        if index >= devices.nDeviceNum:
            raise OSError(f'Hikrobot kamera numarası 0–{devices.nDeviceNum - 1} olmalı.')
        info = cast(devices.pDeviceInfo[index], POINTER(sdk.MV_CC_DEVICE_INFO)).contents
        check(camera.MV_CC_CreateHandle(info), 'kamera tanıtıcısı oluşturma')
        self.created = True
        check(camera.MV_CC_OpenDevice(sdk.MV_ACCESS_Exclusive, 0),
              'kamera açma (MVS önizlemesi açıksa kapatın)')
        self.opened = True
        check(camera.MV_CC_SetEnumValue('TriggerMode', 0), 'serbest görüntü akışını seçme')
        check(camera.MV_CC_SetEnumValue('ExposureAuto', 0), 'otomatik pozlamayı kapatma')
        gain_auto = sdk.MVCC_ENUMVALUE()
        if camera.MV_CC_GetEnumValue('GainAuto', gain_auto) == 0 and gain_auto.nCurValue != 0:
            check(camera.MV_CC_SetEnumValue('GainAuto', 0), 'otomatik kazancı kapatma')
        return self.exposure()

    def float_control(self, node):
        value = self.sdk.MVCC_FLOATVALUE()
        check(self.camera.MV_CC_GetFloatValue(node, value), f'{node} değerini okuma')
        return value.fMin, value.fMax, value.fCurValue

    def exposure(self):
        return self.float_control('ExposureTime')

    def set_float_control(self, node, value):
        if node == 'AcquisitionFrameRate':
            enabled = self.sdk.c_bool()
            if self.camera.MV_CC_GetBoolValue('AcquisitionFrameRateEnable', enabled) == 0 and not enabled.value:
                check(self.camera.MV_CC_SetBoolValue('AcquisitionFrameRateEnable', True), 'kare hızı ayarını açma')
        check(self.camera.MV_CC_SetFloatValue(node, value), f'{node} değerini ayarlama')
        return self.float_control(node)

    def start(self):
        check(self.camera.MV_CC_StartGrabbing(), 'görüntü akışını başlatma')
        self.grabbing = True

    def read(self):
        sdk, camera = self.sdk, self.camera
        output = sdk.MV_FRAME_OUT()
        result = camera.MV_CC_GetImageBuffer(output, 250)
        if result & 0xffffffff in (sdk.MV_E_NODATA, sdk.MV_E_TIMEOUT):
            return None
        check(result, 'kamera karesi alma')
        try:
            info = output.stFrameInfo
            width = info.nExtendWidth or info.nWidth
            height = info.nExtendHeight or info.nHeight
            size = width * height * 3
            if self.rgb_buffer is None or len(self.rgb_buffer) != size:
                self.rgb_buffer = (c_ubyte * size)()
            conversion = sdk.MV_CC_PIXEL_CONVERT_PARAM_EX()
            conversion.nWidth, conversion.nHeight = width, height
            conversion.pSrcData = output.pBufAddr
            conversion.nSrcDataLen = info.nFrameLenEx or info.nFrameLen
            conversion.enSrcPixelType = info.enPixelType
            conversion.enDstPixelType = sdk.PixelType_Gvsp_RGB8_Packed
            conversion.pDstBuffer = self.rgb_buffer
            conversion.nDstBufferSize = size
            check(camera.MV_CC_ConvertPixelTypeEx(conversion), 'RGB görüntü dönüştürme')
            return Image.frombytes('RGB', (width, height), string_at(self.rgb_buffer, size))
        finally:
            camera.MV_CC_FreeImageBuffer(output)

    def close(self):
        if self.grabbing:
            self.camera.MV_CC_StopGrabbing()
        if self.opened:
            self.camera.MV_CC_CloseDevice()
        if self.created:
            self.camera.MV_CC_DestroyHandle()
        if self.initialized:
            self.sdk.MvCamera.MV_CC_Finalize()
