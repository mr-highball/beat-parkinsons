"""Minimal immutable, read-only SQL access through the same system SQLite library as the stock Oracle."""
import ctypes
from ctypes import byref,c_char_p,c_int,c_int64,c_void_p
from pathlib import Path

class Rows(list):
    def fetchall(self):return self
    def fetchone(self):return self[0] if self else None

class ReadOnlySQLite:
    def __init__(self,path):
        self.api=ctypes.WinDLL("winsqlite3.dll")
        self._configure()
        self.db=c_void_p()
        uri=Path(path).resolve().as_uri()+"?mode=ro&immutable=1"
        if self.api.sqlite3_open_v2(uri.encode("utf8"),byref(self.db),0x00000001|0x00000040,None):
            raise RuntimeError("Could not open immutable historical database")
        if self.api.sqlite3_db_readonly(self.db,b"main")!=1:raise RuntimeError("The SQLite connection is not read-only")
        self.version=self.api.sqlite3_libversion().decode()

    def _configure(self):
        proto={
            "sqlite3_libversion":([],c_char_p),
            "sqlite3_open_v2":([c_char_p,ctypes.POINTER(c_void_p),c_int,c_char_p],c_int),
            "sqlite3_db_readonly":([c_void_p,c_char_p],c_int),
            "sqlite3_prepare_v2":([c_void_p,c_char_p,c_int,ctypes.POINTER(c_void_p),ctypes.POINTER(c_char_p)],c_int),
            "sqlite3_bind_text":([c_void_p,c_int,c_char_p,c_int,c_void_p],c_int),
            "sqlite3_step":([c_void_p],c_int),"sqlite3_finalize":([c_void_p],c_int),
            "sqlite3_column_count":([c_void_p],c_int),"sqlite3_column_type":([c_void_p,c_int],c_int),
            "sqlite3_column_int64":([c_void_p,c_int],c_int64),"sqlite3_column_text":([c_void_p,c_int],c_char_p),
            "sqlite3_errmsg":([c_void_p],c_char_p),"sqlite3_close":([c_void_p],c_int)}
        for name,(args,result) in proto.items():
            fn=getattr(self.api,name);fn.argtypes=args;fn.restype=result

    def execute(self,sql,params=()):
        stmt=c_void_p();raw=sql.encode("utf8")
        code=self.api.sqlite3_prepare_v2(self.db,raw,len(raw),byref(stmt),None)
        if code:raise RuntimeError(self.api.sqlite3_errmsg(self.db).decode())
        try:
            for idx,value in enumerate(params,1):
                txt=str(value).encode("utf8")
                if self.api.sqlite3_bind_text(stmt,idx,txt,len(txt),c_void_p(-1)):raise RuntimeError("Failed SQLite text bind")
            result=Rows();n=self.api.sqlite3_column_count(stmt)
            while True:
                code=self.api.sqlite3_step(stmt)
                if code==101:break
                if code!=100:raise RuntimeError(self.api.sqlite3_errmsg(self.db).decode())
                row=[]
                for idx in range(n):
                    t=self.api.sqlite3_column_type(stmt,idx)
                    if t==5:row.append(None)
                    elif t==1:row.append(self.api.sqlite3_column_int64(stmt,idx))
                    else:row.append(self.api.sqlite3_column_text(stmt,idx).decode("utf8"))
                result.append(tuple(row))
            return result
        finally:self.api.sqlite3_finalize(stmt)

    def close(self):
        if self.db and self.api.sqlite3_close(self.db):raise RuntimeError("Historical database remained busy")
        self.db=None

    def __enter__(self):return self
    def __exit__(self,*exc):self.close()
