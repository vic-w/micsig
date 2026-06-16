import pyvisa
import usb.core
import usb.util

# 1. 尝试用 pyvisa 扫描
print("PyVISA 扫描结果:", pyvisa.ResourceManager('@py').list_resources())

# 2. 如果上面依然是空，尝试用 pyusb 看看硬件在不在
print("\n尝试通过 pyusb 寻找硬件:")
devices = usb.core.find(find_all=True)
for dev in devices:
    print(f"找到设备: ID {hex(dev.idVendor)}:{hex(dev.idProduct)}")