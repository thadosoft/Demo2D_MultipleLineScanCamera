# -- coding: utf-8 --
import threading
import time
import sys
import ctypes
import os
import platform
import numpy as np
import cv2 as cv
from PIL import Image
from PyQt5 import QtGui
from ctypes import *
    
from CameraParams_header import *
from MvCameraControl_class import *

# 是否是Mono图像
def Is_mono_data(enGvspPixelType):
    if PixelType_Gvsp_Mono8 == enGvspPixelType or PixelType_Gvsp_Mono10 == enGvspPixelType \
            or PixelType_Gvsp_Mono10_Packed == enGvspPixelType or PixelType_Gvsp_Mono12 == enGvspPixelType \
            or PixelType_Gvsp_Mono12_Packed == enGvspPixelType:
        return True
    else:
        return False


# 是否是彩色图像
def Is_color_data(enGvspPixelType):
    if PixelType_Gvsp_BayerGR8 == enGvspPixelType or PixelType_Gvsp_BayerRG8 == enGvspPixelType \
            or PixelType_Gvsp_BayerGB8 == enGvspPixelType or PixelType_Gvsp_BayerBG8 == enGvspPixelType \
            or PixelType_Gvsp_BayerGR10 == enGvspPixelType or PixelType_Gvsp_BayerRG10 == enGvspPixelType \
            or PixelType_Gvsp_BayerGB10 == enGvspPixelType or PixelType_Gvsp_BayerBG10 == enGvspPixelType \
            or PixelType_Gvsp_BayerGR12 == enGvspPixelType or PixelType_Gvsp_BayerRG12 == enGvspPixelType \
            or PixelType_Gvsp_BayerGB12 == enGvspPixelType or PixelType_Gvsp_BayerBG12 == enGvspPixelType \
            or PixelType_Gvsp_BayerGR10_Packed == enGvspPixelType or PixelType_Gvsp_BayerRG10_Packed == enGvspPixelType \
            or PixelType_Gvsp_BayerGB10_Packed == enGvspPixelType or PixelType_Gvsp_BayerBG10_Packed == enGvspPixelType \
            or PixelType_Gvsp_BayerGR12_Packed == enGvspPixelType or PixelType_Gvsp_BayerRG12_Packed == enGvspPixelType \
            or PixelType_Gvsp_BayerGB12_Packed == enGvspPixelType or PixelType_Gvsp_BayerBG12_Packed == enGvspPixelType \
            or PixelType_Gvsp_YUV422_Packed == enGvspPixelType or PixelType_Gvsp_YUV422_YUYV_Packed == enGvspPixelType:
        return True
    else:
        return False


# Mono图像转为python数组
def Mono_numpy(data, nWidth, nHeight):
    data_ = np.frombuffer(data, count=int(nWidth * nHeight), dtype=np.uint8, offset=0)
    data_mono_arr = data_.reshape(nHeight, nWidth)
    numArray = np.zeros([nHeight, nWidth, 1], "uint8")
    numArray[:, :, 0] = data_mono_arr
    return numArray


# 彩色图像转为python数组
def Color_numpy(data, nWidth, nHeight):
    data_ = np.frombuffer(data, count=int(nWidth * nHeight * 3), dtype=np.uint8, offset=0)
    data_r = data_[0:nWidth * nHeight * 3:3]
    data_g = data_[1:nWidth * nHeight * 3:3]
    data_b = data_[2:nWidth * nHeight * 3:3]

    data_r_arr = data_r.reshape(nHeight, nWidth)
    data_g_arr = data_g.reshape(nHeight, nWidth)
    data_b_arr = data_b.reshape(nHeight, nWidth)
    numArray = np.zeros([nHeight, nWidth, 3], "uint8")

    numArray[:, :, 0] = data_r_arr
    numArray[:, :, 1] = data_g_arr
    numArray[:, :, 2] = data_b_arr
    return numArray

class CameraOperation():

    def __init__(self,obj_cam,st_device_list,n_connect_num=0,b_open_device=False,b_start_grabbing = False,h_thread_handle=None,\
                b_thread_opened=False,st_frame_info=None,b_save_bmp=False,b_save_jpg=False,buf_save_image=None):

        self.obj_cam = obj_cam
        self.st_device_list = st_device_list
        self.n_connect_num = n_connect_num
        self.b_open_device = b_open_device
        self.b_start_grabbing = b_start_grabbing 
        self.b_thread_opened = b_thread_opened
        self.st_frame_info = MV_FRAME_OUT_INFO_EX()
        self.b_save_bmp = b_save_bmp
        self.b_save_jpg = b_save_jpg
        self.buf_save_image = buf_save_image
        self.buf_save_image_len = 0
        self.h_thread_handle = h_thread_handle
        self.buf_lock = threading.Lock()  # 取图和存图的buffer锁
        self.exit_flag = 0
        self.frame_count = 0
        self.lost_frame_count = 0

        self.currentImg = None
        self.procImg = None
        self.processedTime = -1

    # 转为16进制字符串
    def to_hex_str(self, num):
        chaDic = {10: 'a', 11: 'b', 12: 'c', 13: 'd', 14: 'e', 15: 'f'}
        hexStr = ""
        if num < 0:
            num = num + 2**32
        while num >= 16:
            digit = num % 16
            hexStr = chaDic.get(digit, str(digit)) + hexStr
            num //= 16
        hexStr = chaDic.get(num, str(num)) + hexStr
        return hexStr

    # 打开相机
    def open_device(self):
        if self.b_open_device is False:
            # ch:选择设备并创建句柄 | en:Select device and create handle
            nConnectionNum = int(self.n_connect_num)
            stDeviceList = cast(self.st_device_list.pDeviceInfo[int(nConnectionNum)], 
                                POINTER(MV_CC_DEVICE_INFO)).contents
            self.obj_cam = MvCamera()
            ret = self.obj_cam.MV_CC_CreateHandle(stDeviceList)
            if ret != 0:
                self.obj_cam.MV_CC_DestroyHandle()
                return ret

            ret = self.obj_cam.MV_CC_OpenDevice(MV_ACCESS_Exclusive, 0)
            if ret != 0:
                self.b_open_device = False
                self.b_thread_opened = False
                return ret
            self.b_open_device = True
            self.b_thread_opened = False

            # ch:探测网络最佳包大小(只对GigE相机有效) | en:Detection network optimal package size(It only works for the GigE camera)
            if stDeviceList.nTLayerType == MV_GIGE_DEVICE:
                nPacketSize = self.obj_cam.MV_CC_GetOptimalPacketSize()
                if int(nPacketSize) > 0:
                    ret = self.obj_cam.MV_CC_SetIntValue("GevSCPSPacketSize",nPacketSize)
                    if ret != 0:
                        print("warning: set packet size fail! ret[0x%x]" % ret)
                else:
                    print("warning: packet size is invalid[%d]" % nPacketSize)

            stBool = c_bool(False)
            ret =self.obj_cam.MV_CC_GetBoolValue("AcquisitionFrameRateEnable", stBool)
            if ret != 0:
                print("warning: get acquisition frame rate enable fail! ret[0x%x]" % ret)

            # ch:设置触发模式为off | en:Set trigger mode as off
            ret = self.obj_cam.MV_CC_SetEnumValueByString("TriggerMode", "Off")
            if ret != 0:
                print("warning: set trigger mode off fail! ret[0x%x]" % ret)
            return 0
        return 0
            
    # 开始取图
    def start_grabbing(self, n_index,  win_handle):
        if not self.b_start_grabbing and self.b_open_device:
            ret = self.obj_cam.MV_CC_StartGrabbing()
            if ret != 0:
                self.b_start_grabbing = False
                return ret
            self.b_start_grabbing = True
            print("start grabbing " + str(n_index) + "successfully!")
            try:
                self.exit_flag = threading.Event()
                self.h_thread_handle = threading.Thread(target=CameraOperation.work_thread, args=(self, n_index, win_handle, self.exit_flag))
                self.h_thread_handle.start()
                self.b_thread_opened = True
            except TypeError:
                print('error: unable to start thread')
                self.b_start_grabbing = False
            return 0
        return MV_E_CALLORDER

    # 停止取图
    def stop_grabbing(self):
        if (self.b_start_grabbing is True) and (self.b_open_device is True):
            # 退出线程
            if self.b_thread_opened:
                self.exit_flag.set()
                self.h_thread_handle.join()
                self.b_thread_opened = False
            ret = self.obj_cam.MV_CC_StopGrabbing()
            if ret != 0:
                return ret
            self.b_start_grabbing = False
            return 0
        return MV_E_CALLORDER

    # 关闭相机
    def close_device(self):
        if self.b_open_device:
            #退出线程
            if self.b_thread_opened:
                self.exit_flag.set()
                self.h_thread_handle.join()
                self.b_thread_opened = False
            if self.b_start_grabbing:
                ret = self.obj_cam.MV_CC_StopGrabbing()
                if ret != 0:
                    return ret
                self.b_start_grabbing = False
            ret = self.obj_cam.MV_CC_CloseDevice()
            if ret != 0:
                return ret
                
        # ch:销毁句柄 | Destroy handle
        self.obj_cam.MV_CC_DestroyHandle()
        self.b_open_device = False
        return 0

    # 设置触发模式
    def set_trigger_mode(self, trigger_mode):
        if True == self.b_open_device:
            if "continuous" == trigger_mode:
                ret = self.obj_cam.MV_CC_SetEnumValueByString("TriggerMode","Off")
                if ret != 0:
                    return ret
                return 0
            if "triggermode" == trigger_mode:
                ret = self.obj_cam.MV_CC_SetEnumValueByString("TriggerMode","On")
                if ret != 0:
                    return ret
                return 0

    # 设置触发源
    def set_trigger_source(self, trigger_source):
        if self.b_open_device is True:
            if "software" == trigger_source:
                ret = self.obj_cam.MV_CC_SetEnumValueByString("TriggerSource", "Software")
                if ret != 0:
                    return ret
                return 0
            else:
                ret = self.obj_cam.MV_CC_SetEnumValueByString("TriggerSource", "Line0")
                if ret != 0:
                    return ret
                return 0

    # 软触发一次
    def trigger_once(self):
        if self.b_open_device is True:
            ret = self.obj_cam.MV_CC_SetCommandValue("TriggerSoftware")
            return ret

    def set_exposure_time(self, str_value):
        if self.b_open_device is True:
            self.obj_cam.MV_CC_SetEnumValue("ExposureAuto", 0)
            time.sleep(0.2)
            ret = self.obj_cam.MV_CC_SetFloatValue("ExposureTime", float(str_value))
            if ret != 0:
                print('show error', 'set exposure time fail! ret = ' + self.to_hex_str(ret))
                return ret
        return 0

    def set_gain(self, str_value):
        if self.b_open_device is True:
            self.obj_cam.MV_CC_SetEnumValue("GainAuto", 0)
            time.sleep(0.2)
            ret = self.obj_cam.MV_CC_SetFloatValue("Gain", float(str_value))
            if ret != 0:
                print('show error', 'set gain fail! ret = ' + self.to_hex_str(ret))
                return ret
        return 0

    def set_frame_rate(self, str_value):
        if self.b_open_device is True:
            ret = self.obj_cam.MV_CC_SetFloatValue("AcquisitionFrameRate", float(str_value))
            return ret
        return 0

    # ===================================LineScan Camera=================================
    def set_line_trigger_mode(self, enable):
        if not self.b_open_device:
            return MV_E_CALLORDER
        
        if enable:
            # Make sure AcquitionsLineRate is disabled
            ret = self.obj_cam.MV_CC_SetBoolValue("AcquisitionLineRateEnable", False)
            if ret != 0:
                print("warning: disable acquisition line rate fail! ret[0x%x]" % ret)
                
            # Set TriggerSelector to LineStart
            ret = self.obj_cam.MV_CC_SetEnumValue("TriggerSelector", 9)
            if ret != 0:
                print("warning: set trigger selector LineStart fail! ret[0x%x]" % ret)

            # Set TriggerMode On
            ret = self.obj_cam.MV_CC_SetEnumValue("TriggerMode", 1)
            if ret != 0:
                return ret

            # Set TriggerSource to EncoderModuleOut
            ret = self.obj_cam.MV_CC_SetEnumValue("TriggerSource", 6)
            if ret != 0:
                return ret
        else:
            ret = self.obj_cam.MV_CC_SetEnumValue("TriggerMode", 0)
            if ret != 0:
                return ret

        return MV_OK
    
    def set_encoder_parameters(self, encoder_selector=0, encoder_source_a=0, encoder_source_b=1, 
                               encoder_output_mode="ForwardOnly", encoder_counter_mode="FollowDirection"):
        """Set encoder parameters for line scan camera"""
        if not self.b_open_device:
            return MV_E_CALLORDER

        ret = self.obj_cam.MV_CC_SetEnumValue("EncoderSelector", encoder_selector)
        if ret != 0:
            print("warning: set encoder selector fail! ret[0x%x]" % ret)
            return ret
        ret = self.obj_cam.MV_CC_SetEnumValue("EncoderSourceA", encoder_source_a)
        if ret != 0:
            print("warning: set encoder source A fail! ret[0x%x]" % ret)
            return ret
        ret = self.obj_cam.MV_CC_SetEnumValue("EncoderSourceB", encoder_source_b)
        if ret != 0:
            print("warning: set encoder source B fail! ret[0x%x]" % ret)
            return ret
        ret = self.obj_cam.MV_CC_SetEnumValueByString("EncoderOutputMode", encoder_output_mode)
        if ret != 0:
            print("warning: set encoder output mode fail! ret[0x%x]" % ret)
            return ret
        ret = self.obj_cam.MV_CC_SetEnumValueByString("EncoderCounterMode", encoder_counter_mode)
        if ret != 0:
            print("warning: set encoder counter mode fail! ret[0x%x]" % ret)
            return ret
        print("Encoder parameters set successfully")
        return MV_OK
            
    def get_encoder_value(self):
        if not self.b_open_device:
            return -1
        stIntParam = MVCC_INTVALUE()
        memset(byref(stIntParam), 0, sizeof(MVCC_INTVALUE))
        ret = self.obj_cam.MV_CC_GetIntValue("EncoderCounter", stIntParam)
        return stIntParam.nCurValue if ret == 0 else -1
    
    # 取图线程函数
    def work_thread(self, n_index, win_handle, exit_flag):
        stOutFrame = MV_FRAME_OUT()
        memset(byref(stOutFrame), 0, sizeof(stOutFrame))

        while not exit_flag.is_set():
            ret = self.obj_cam.MV_CC_GetImageBuffer(stOutFrame, 1000)
            if 0 != ret:
                continue
            
            # Copy image data to save buffer
            self.buf_lock.acquire()
            if self.buf_save_image_len < stOutFrame.stFrameInfo.nFrameLen:
                if self.buf_save_image is not None:
                    del self.buf_save_image
                    self.buf_save_image = None
                self.buf_save_image = (c_ubyte * stOutFrame.stFrameInfo.nFrameLen)()
                self.buf_save_image_len = stOutFrame.stFrameInfo.nFrameLen

            memmove(byref(self.st_frame_info), byref(stOutFrame.stFrameInfo), sizeof(MV_FRAME_OUT_INFO_EX))
            memmove(byref(self.buf_save_image), stOutFrame.pBufAddr, self.st_frame_info.nFrameLen)
            self.buf_lock.release()

            # # 使用Display接口显示图像
            # stDisplayParam = MV_DISPLAY_FRAME_INFO()
            # memset(byref(stDisplayParam), 0, sizeof(stDisplayParam))
            # stDisplayParam.hWnd = int(win_handle)
            # stDisplayParam.nWidth = stOutFrame.stFrameInfo.nWidth
            # stDisplayParam.nHeight = stOutFrame.stFrameInfo.nHeight
            # stDisplayParam.enPixelType = stOutFrame.stFrameInfo.enPixelType
            # stDisplayParam.pData = stOutFrame.pBufAddr
            # stDisplayParam.nDataLen = stOutFrame.stFrameInfo.nFrameLen
            # self.obj_cam.MV_CC_DisplayOneFrame(stDisplayParam)

            # 释放缓存
            self.obj_cam.MV_CC_FreeImageBuffer(stOutFrame)
            
            start_time = time.time()

            nWidth = self.st_frame_info.nWidth
            nHeight = self.st_frame_info.nHeight
            enPixelType = self.st_frame_info.enPixelType
            numArray = None
            mode = None

            stConvertParam = MV_CC_PIXEL_CONVERT_PARAM()
            memset(byref(stConvertParam), 0, sizeof(stConvertParam))
            stConvertParam.nWidth = nWidth
            stConvertParam.nHeight = nHeight
            stConvertParam.pSrcData = cast(self.buf_save_image, POINTER(c_ubyte))
            stConvertParam.nSrcDataLen = self.st_frame_info.nFrameLen
            stConvertParam.enSrcPixelType = enPixelType

            if PixelType_Gvsp_RGB8_Packed == enPixelType:
                numArray = Color_numpy(self.buf_save_image, nWidth, nHeight)
                mode = "RGB"

            elif PixelType_Gvsp_Mono8 == enPixelType:
                numArray = Mono_numpy(self.buf_save_image, nWidth, nHeight)
                mode = "L"

            elif Is_color_data(enPixelType):
                nConvertSize = nWidth * nHeight * 3
                stConvertParam.enDstPixelType = PixelType_Gvsp_RGB8_Packed
                stConvertParam.pDstBuffer = (c_ubyte * nConvertSize)()
                stConvertParam.nDstBufferSize = nConvertSize
                ret = self.obj_cam.MV_CC_ConvertPixelType(stConvertParam)
                if ret != 0:
                    print("Camera[%d]: convert pixel fail! ret = %s" % (n_index, self.to_hex_str(ret)))
                    continue
                img_buff = (c_ubyte * nConvertSize)()
                self.buf_lock.acquire()
                cdll.msvcrt.memcpy(byref(img_buff), stConvertParam.pDstBuffer, nConvertSize)
                self.buf_lock.release()
                numArray = Color_numpy(img_buff, nWidth, nHeight)
                mode = "RGB"

            elif Is_mono_data(enPixelType):
                nConvertSize = nWidth * nHeight
                stConvertParam.enDstPixelType = PixelType_Gvsp_Mono8
                stConvertParam.pDstBuffer = (c_ubyte * nConvertSize)()
                stConvertParam.nDstBufferSize = nConvertSize
                ret = self.obj_cam.MV_CC_ConvertPixelType(stConvertParam)
                if ret != 0:
                    print("Camera[%d]: convert pixel fail! ret = %s" % (n_index, self.to_hex_str(ret)))
                    continue
                self.buf_lock.acquire()
                cdll.msvcrt.memcpy(byref(self.buf_save_image), stConvertParam.pDstBuffer, nConvertSize)
                self.buf_lock.release()
                numArray = Mono_numpy(self.buf_save_image, nWidth, nHeight)
                mode = "L"

            if numArray is not None and mode is not None:
                current_image = Image.frombuffer(mode, (nWidth, nHeight), numArray.astype('uint8'))
                self.currentImg = current_image
                self.procImg = current_image

            end_time = time.time()
            self.processedTime = float(end_time - start_time)
 
            
    def show_image(self, widget, img):
        if img is None:
            return
        widgetHeight = widget.height()
        widgetWidth = widget.width()
        if widgetHeight <= 0 or widgetWidth <= 0:
            return
            
        img_np = np.array(img)
        img_np = cv.resize(img_np, (widgetWidth, widgetHeight))
        if img_np.ndim == 2:
            img_np = cv.cvtColor(img_np, cv.COLOR_GRAY2RGB)
        qimage = QtGui.QImage(img_np.data, img_np.shape[1],
                              img_np.shape[0],
                              img_np.shape[1] * 3,
                              QtGui.QImage.Format_RGB888)
        pixmap = QtGui.QPixmap.fromImage(qimage)
        widget.setPixmap(pixmap)


    def update_time(self, label):
        if self.processedTime != -1:
            label.setText(f"{self.processedTime:.4f}")
        else:
            label.setText("0.00")


    # 存BMP图像
    def save_bmp(self):
        if 0 == self.buf_save_image:
            return

        # 获取缓存锁
        self.buf_lock.acquire()

        file_path = "cam" + str(self.n_connect_num) + "_" + str(self.st_frame_info.nFrameNum) + ".bmp"
        c_file_path = file_path.encode('ascii')

        stSaveParam = MV_SAVE_IMAGE_TO_FILE_PARAM_EX()
        stSaveParam.enPixelType = self.st_frame_info.enPixelType  # ch:相机对应的像素格式 | en:Camera pixel type
        stSaveParam.nWidth = self.st_frame_info.nWidth  # ch:相机对应的宽 | en:Width
        stSaveParam.nHeight = self.st_frame_info.nHeight  # ch:相机对应的高 | en:Height
        stSaveParam.nDataLen = self.st_frame_info.nFrameLen
        stSaveParam.pData = cast(self.buf_save_image, POINTER(c_ubyte))
        stSaveParam.enImageType = MV_Image_Bmp  # ch:需要保存的图像类型 | en:Image format to save
        stSaveParam.pcImagePath = ctypes.create_string_buffer(c_file_path)
        stSaveParam.iMethodValue = 1
        ret = self.obj_cam.MV_CC_SaveImageToFileEx(stSaveParam)

        self.buf_lock.release()

        return ret
