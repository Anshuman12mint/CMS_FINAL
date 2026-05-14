from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.fees.FeeDTO import FeeDTO, FeeWriteRequest
from APP.CMS_BASICS.fees.FeeRepository import FeeRepository
from APP.CMS_BASICS.fees.FeeService import FeeService
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository

router = APIRouter(prefix="/api/fees", tags=["fees"], dependencies=[Depends(getCurrentUser)])


def getFeeService(session: Session = Depends(getDbSession)) -> FeeService:
    return FeeService(session, FeeRepository(session), StudentRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[FeeDTO])
def getFees(
    studentId: int | None = Query(default=None),
    statusValue: str | None = Query(default=None, alias="status"),
    sortDir: str = Query(default="desc"),
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[FeeDTO]:
    return resolveFeeList(studentId, statusValue, sortDir, currentUser, feeService, authorizationService)


@router.get("/page", response_model=PageResponse[FeeDTO])
def getFeesPage(
    studentId: int | None = Query(default=None),
    statusValue: str | None = Query(default=None, alias="status"),
    sortDir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> PageResponse[FeeDTO]:
    return paginateItems(resolveFeeList(studentId, statusValue, sortDir, currentUser, feeService, authorizationService), page, pageSize)


@router.get("/{feeId}", response_model=FeeDTO)
def getFee(
    feeId: int,
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> FeeDTO:
    fee = feeService.findFee(feeId)
    student = feeService.findStudent(fee.studentId)
    authorizationService.ensureFeeStudentAccess(currentUser, student)
    return feeService.toDto(fee)


@router.post("", response_model=FeeDTO, status_code=status.HTTP_201_CREATED)
def createFee(
    request: FeeWriteRequest,
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> FeeDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create fees")
    return feeService.createFee(request)


@router.put("/{feeId}", response_model=FeeDTO)
def updateFee(
    feeId: int,
    request: FeeWriteRequest,
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> FeeDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update fees")
    return feeService.updateFee(feeId, request)


@router.delete("/{feeId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteFee(
    feeId: int,
    currentUser=Depends(getCurrentUser),
    feeService: FeeService = Depends(getFeeService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete fees")
    feeService.deleteFee(feeId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def resolveFeeList(
    studentId: int | None,
    statusValue: str | None,
    sortDir: str,
    currentUser,
    feeService: FeeService,
    authorizationService: AuthorizationService,
) -> list[FeeDTO]:
    if authorizationService.isAdminOrStaff(currentUser):
        return feeService.getFees(studentId, statusValue=statusValue, sortDir=sortDir)
    if authorizationService.isStudent(currentUser):
        currentStudent = authorizationService.requireCurrentStudent(currentUser)
        if studentId is not None and studentId != currentStudent.studentId:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students can only view their own fees")
        return feeService.getFees(currentStudent.studentId, statusValue=statusValue, sortDir=sortDir)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only staff, admins, or the owning student can view fees")
