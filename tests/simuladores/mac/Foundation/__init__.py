class NSData:
    def __init__(self, b): self.b = b
    @classmethod
    def dataWithBytes_length_(cls, b, n): return cls(bytes(b)[:n])
class NSURL:
    def __init__(self, p): self.p = p
    @classmethod
    def fileURLWithPath_(cls, p): return cls(p)
class NSDictionary(dict):
    @classmethod
    def dictionary(cls): return cls()
class NSBundle:
    @classmethod
    def mainBundle(cls): return cls()
    def localizedInfoDictionary(self): return {}
    def infoDictionary(self): return {}
