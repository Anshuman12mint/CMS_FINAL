from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.Staff.StaffDTO import StaffDTO, StaffWriteRequest
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.CMS_BASICS.Staff.StaffService import StaffService

router = APIRouter(prefix="/api/staff", tags=["staff"], dependencies=[Depends(getCurrentUser)])


def getStaffService(session: Session = Depends(getDbSession)) -> StaffService:
    return StaffService(session, StaffRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[StaffDTO])
def getStaffMembers(
    currentUser=Depends(getCurrentUser),
    staffService: StaffService = Depends(getStaffService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[StaffDTO]:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can view staff records")
    return staffService.getAllStaff()


@router.get("/{staffId}", response_model=StaffDTO)
def getStaff(
    staffId: int,
    currentUser=Depends(getCurrentUser),
    staffService: StaffService = Depends(getStaffService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StaffDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can view staff records")
    return staffService.getStaff(staffId)


@router.post("", response_model=StaffDTO, status_code=status.HTTP_201_CREATED)
def createStaff(
    request: StaffWriteRequest,
    currentUser=Depends(getCurrentUser),
    staffService: StaffService = Depends(getStaffService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StaffDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create staff records")
    return staffService.createStaff(request)


@router.put("/{staffId}", response_model=StaffDTO)
def updateStaff(
    staffId: int,
    request: StaffWriteRequest,
    currentUser=Depends(getCurrentUser),
    staffService: StaffService = Depends(getStaffService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StaffDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update staff records")
    return staffService.updateStaff(staffId, request)


@router.delete("/{staffId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteStaff(
    staffId: int,
    currentUser=Depends(getCurrentUser),
    staffService: StaffService = Depends(getStaffService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete staff records")
    staffService.deleteStaff(staffId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
